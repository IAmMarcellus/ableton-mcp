"""Host detection shared by the client and diagnostic tools."""

import os
import platform
from ipaddress import IPv4Address, IPv4Network

import psutil


def running_in_wsl() -> bool:
    return any(tag in platform.release().lower() for tag in ("wsl", "microsoft"))


_PRIVATE_NETWORKS = tuple(
    IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)


def get_ableton_connection_details(port: int = 9877, is_wsl: bool = False) -> tuple[str, int]:
    """Use loopback unless both sides of a WSL setup specify a private interface."""
    configured_port = os.environ.get("ABLETON_MCP_PORT")
    if (
        configured_port
        and configured_port.isascii()
        and configured_port.isdigit()
        and len(configured_port) <= 5
    ):
        candidate = int(configured_port)
        if 1 <= candidate <= 65535:
            port = candidate
    wsl = is_wsl or platform.system() == "Windows"
    configured = os.environ.get("ABLETON_MCP_HOST")
    if configured is None and wsl:
        configured = os.environ.get("ABLETON_MCP_WSL_HOST")
    try:
        host = IPv4Address(configured or "")
    except ValueError:
        return "localhost", port
    if host.is_loopback or (wsl and any(host in network for network in _PRIVATE_NETWORKS)):
        return str(host), port
    return "localhost", port


def is_ableton_running() -> bool:
    for proc in psutil.process_iter(["name"]):
        try:
            if "Live" in (proc.info["name"] or ""):
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return False
