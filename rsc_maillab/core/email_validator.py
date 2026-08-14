from __future__ import annotations

import re

import dns.exception
import dns.resolver


EMAIL_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


def validate_email_format(
    address: str,
) -> bool:

    address = address.strip()

    if not address:
        return False

    return bool(
        EMAIL_RE.fullmatch(
            address
        )
    )


def extract_domain(
    address: str,
) -> str:

    return (
        address
        .rsplit(
            "@",
            1,
        )[1]
        .lower()
    )


def domain_has_mx(
    domain: str,
) -> tuple[bool, list[str]]:

    domain = (
        domain
        .strip()
        .lower()
    )

    if not domain:
        return False, []

    try:
        answers = dns.resolver.resolve(
            domain,
            "MX",
            lifetime=5.0,
        )

    except (
        dns.resolver.NXDOMAIN,
        dns.resolver.NoAnswer,
        dns.resolver.NoNameservers,
        dns.exception.Timeout,
    ):
        return False, []

    servers = []

    for answer in answers:
        exchange = str(
            answer.exchange
        ).rstrip(
            "."
        )

        servers.append(
            exchange
        )

    return bool(servers), servers


def validate_recipient(
    address: str,
) -> dict:

    address = address.strip()

    result = {
        "address": address,
        "format_valid": False,
        "domain": "",
        "mx_valid": False,
        "mx_servers": [],
        "valid": False,
        "status": "",
    }

    if not validate_email_format(
        address
    ):
        result["status"] = (
            "Formato inválido"
        )

        return result

    result["format_valid"] = True

    domain = extract_domain(
        address
    )

    result["domain"] = domain

    mx_valid, mx_servers = domain_has_mx(
        domain
    )

    result["mx_valid"] = mx_valid
    result["mx_servers"] = mx_servers

    if not mx_valid:
        result["status"] = (
            "Dominio sin servidor MX"
        )

        return result

    result["valid"] = True
    result["status"] = (
        "Dirección y dominio válidos"
    )

    return result
