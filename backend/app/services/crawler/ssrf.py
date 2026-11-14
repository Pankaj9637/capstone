"""SSRF (Server-Side Request Forgery) Protection Module.

Implements strict validation:
1. Scheme verification (http/https only)
2. Domain whitelist matching (e.g. *.college.edu)
3. Pre-flight DNS resolution
4. Private, loopback, link-local, and cloud metadata IP rejection (RFC 1918, RFC 3927, IPv6)
5. Controlled redirect handling with re-validation on every hop
"""

import ipaddress
import socket
from urllib.parse import urlparse
from typing import List, Optional, Set
import httpx
from app.core.logging import logger

# Blocked IP Networks
BLOCKED_NETWORKS = [
    # IPv4 Private / Internal
    ipaddress.ip_network("127.0.0.0/8"),      # Loopback
    ipaddress.ip_network("10.0.0.0/8"),       # Private RFC 1918
    ipaddress.ip_network("172.16.0.0/12"),    # Private RFC 1918
    ipaddress.ip_network("192.168.0.0/16"),   # Private RFC 1918
    ipaddress.ip_network("169.254.0.0/16"),   # Link-Local / Cloud Metadata (169.254.169.254)
    ipaddress.ip_network("0.0.0.0/8"),        # Current network
    ipaddress.ip_network("100.64.0.0/10"),    # Shared Address Space (Carrier Grade NAT)
    ipaddress.ip_network("192.0.0.0/24"),     # IETF Protocol Assignments
    ipaddress.ip_network("192.0.2.0/24"),     # TEST-NET-1
    ipaddress.ip_network("198.18.0.0/15"),    # Benchmarking
    ipaddress.ip_network("198.51.100.0/24"),  # TEST-NET-2
    ipaddress.ip_network("203.0.113.0/24"),   # TEST-NET-3
    ipaddress.ip_network("224.0.0.0/4"),      # Multicast
    ipaddress.ip_network("240.0.0.0/4"),      # Reserved
    ipaddress.ip_network("255.255.255.255/32"), # Broadcast
    
    # IPv6 Internal / Link-Local
    ipaddress.ip_network("::1/128"),          # Loopback
    ipaddress.ip_network("fc00::/7"),         # Unique Local
    ipaddress.ip_network("fe80::/10"),        # Link-Local Unicast
    ipaddress.ip_network("fec0::/10"),        # Site-Local (Deprecated)
    ipaddress.ip_network("ff00::/8"),         # Multicast
    ipaddress.ip_network("::ffff:0:0/96"),    # IPv4-mapped IPv6
]


class SSRFValidationError(Exception):
    """Raised when an outbound URL violates SSRF safety constraints."""
    pass


def is_ip_blocked(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Check if an IP address belongs to any blocked or non-routable range."""
    # Convert IPv4-mapped IPv6 to standard IPv4 if applicable
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped

    for network in BLOCKED_NETWORKS:
        if ip in network:
            return True
            
    if ip.is_loopback or ip.is_private or ip.is_reserved or ip.is_link_local:
        return True

    return False


def validate_domain_allowed(hostname: str, allowed_domains: List[str]) -> bool:
    """Check whether a hostname matches the whitelist of allowed domains/wildcards.
    
    Matches exact domain or subdomains. e.g.:
    If 'college.edu' is in allowed_domains:
    - 'college.edu' -> True
    - 'www.college.edu' -> True
    - 'cs.dept.college.edu' -> True
    - 'evil-college.edu' -> False
    - 'college.edu.attacker.com' -> False
    """
    if not allowed_domains:
        # If no domain filter is provided, fail-safe: reject
        return False

    clean_host = hostname.lower().strip()
    
    # Strip port if present
    if ":" in clean_host:
        clean_host = clean_host.split(":")[0]

    for pattern in allowed_domains:
        pattern = pattern.lower().strip()
        if pattern.startswith("*."):
            suffix = pattern[2:]
            if clean_host == suffix or clean_host.endswith("." + suffix):
                return True
        else:
            if clean_host == pattern or clean_host.endswith("." + pattern):
                return True

    return False


def resolve_and_verify_target(url: str, allowed_domains: Optional[List[str]] = None) -> List[str]:
    """Validate URL scheme, domain whitelist, and DNS resolution against SSRF.
    
    Returns list of resolved safe IP addresses.
    Raises SSRFValidationError on violation.
    """
    parsed = urlparse(url)
    
    # 1. Scheme verification
    if parsed.scheme.lower() not in ("http", "https"):
        raise SSRFValidationError(f"Invalid URL scheme '{parsed.scheme}'. Only HTTP and HTTPS are permitted.")

    hostname = parsed.hostname
    if not hostname:
        raise SSRFValidationError("URL lacks a valid hostname.")

    # 2. Check for localhost keywords or obvious IP tricks
    if hostname.lower() in ("localhost", "local", "broadcasthost", "ip6-localhost", "ip6-loopback"):
        raise SSRFValidationError(f"Access to localhost/loopback '{hostname}' is blocked.")

    # 3. Domain whitelist verification
    if allowed_domains and not validate_domain_allowed(hostname, allowed_domains):
        raise SSRFValidationError(
            f"Host '{hostname}' is not in the approved college domain whitelist ({allowed_domains})."
        )

    # 4. Resolve DNS to IP addresses
    resolved_ips: List[str] = []
    try:
        # Resolve both IPv4 and IPv6
        addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        for res in addr_info:
            sockaddr = res[4]
            ip_str = sockaddr[0]
            if ip_str not in resolved_ips:
                resolved_ips.append(ip_str)
    except socket.gaierror as e:
        raise SSRFValidationError(f"Failed to resolve DNS for host '{hostname}': {e}")

    if not resolved_ips:
        raise SSRFValidationError(f"DNS resolution produced no IP addresses for host '{hostname}'.")

    # 5. Check all resolved IPs against blocked ranges
    for ip_str in resolved_ips:
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError:
            raise SSRFValidationError(f"Malformed IP address resolved: {ip_str}")

        if is_ip_blocked(ip_obj):
            raise SSRFValidationError(
                f"Host '{hostname}' resolved to blocked/private IP address {ip_str}."
            )

    return resolved_ips


class SafeHTTPClient:
    """SSRF-Safe HTTP Client wrapper with controlled redirect checking."""

    def __init__(self, allowed_domains: Optional[List[str]] = None, timeout: float = 15.0, max_redirects: int = 5):
        self.allowed_domains = allowed_domains or []
        self.timeout = timeout
        self.max_redirects = max_redirects

    async def fetch(self, url: str) -> httpx.Response:
        """Fetch URL safely, validating every redirect hop against SSRF rules."""
        current_url = url
        redirect_count = 0

        async with httpx.AsyncClient(follow_redirects=False, timeout=self.timeout) as client:
            while True:
                # Validate current URL and resolved target
                resolve_and_verify_target(current_url, self.allowed_domains)

                response = await client.get(
                    current_url,
                    headers={
                        "User-Agent": "CollegeRAG-Crawler/1.0 (+https://college.edu/bot; contact: admin@college.edu)"
                    }
                )

                if response.is_redirect:
                    redirect_count += 1
                    if redirect_count > self.max_redirects:
                        raise SSRFValidationError(f"Too many redirects (exceeded limit {self.max_redirects}).")

                    location = response.headers.get("location")
                    if not location:
                        raise SSRFValidationError("Redirect response missing Location header.")

                    # Handle relative redirects
                    next_url = str(response.url.join(location))
                    logger.info(f"Safe crawler following redirect {redirect_count}: {current_url} -> {next_url}")
                    current_url = next_url
                else:
                    return response
