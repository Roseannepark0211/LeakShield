"""Windows firewall rule management for Kill Switch."""

import logging
import subprocess

logger = logging.getLogger(__name__)

RULE_NAME_BLOCK = "LeakShield_KillSwitch_BlockAll"
RULE_NAME_ALLOW_PROXY = "LeakShield_KillSwitch_AllowProxy"
RULE_NAME_ALLOW_LOOPBACK = "LeakShield_KillSwitch_AllowLoopback"


def _run_netsh(args: list[str]) -> tuple[bool, str]:
    """Run a netsh advfirewall command."""
    cmd = ["netsh", "advfirewall", "firewall"] + args
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=10, check=False,
        )
        success = result.returncode == 0
        output = result.stdout if success else result.stderr
        return success, output.strip()
    except Exception as e:
        logger.error(f"Firewall command failed: {e}")
        return False, str(e)


def _rule_exists(name: str) -> bool:
    """Check if a firewall rule exists."""
    success, output = _run_netsh(["show", "rule", f"name={name}"])
    # Use return code + output length instead of locale-dependent string matching
    return success and len(output) > 50


def enable_kill_switch(proxy_process: str = "SakuraCat.exe") -> bool:
    """Enable kill switch: block all outbound except proxy process and loopback."""
    logger.info("Enabling Kill Switch...")

    # Clean up any existing rules first (idempotent)
    if is_kill_switch_active():
        logger.info("Existing Kill Switch rules found, cleaning up first")
        disable_kill_switch()

    # Rule 1: Allow proxy process outbound
    ok1, _ = _run_netsh([
        "add", "rule",
        f"name={RULE_NAME_ALLOW_PROXY}",
        "dir=out",
        "action=allow",
        f"program={proxy_process}",
        "enable=yes",
    ])

    # Rule 2: Allow loopback
    ok2, _ = _run_netsh([
        "add", "rule",
        f"name={RULE_NAME_ALLOW_LOOPBACK}",
        "dir=out",
        "action=allow",
        "remoteip=127.0.0.1",
        "enable=yes",
    ])

    # Rule 3: Block all other outbound
    ok3, _ = _run_netsh([
        "add", "rule",
        f"name={RULE_NAME_BLOCK}",
        "dir=out",
        "action=block",
        "enable=yes",
    ])

    if ok1 and ok2 and ok3:
        logger.info("Kill Switch enabled successfully")
        return True
    else:
        logger.error("Failed to enable Kill Switch")
        disable_kill_switch()  # cleanup partial rules
        return False


def disable_kill_switch() -> bool:
    """Remove all kill switch rules."""
    logger.info("Disabling Kill Switch...")
    all_ok = True
    for rule_name in [RULE_NAME_BLOCK, RULE_NAME_ALLOW_PROXY, RULE_NAME_ALLOW_LOOPBACK]:
        ok, _ = _run_netsh(["delete", "rule", f"name={rule_name}"])
        if not ok:
            all_ok = False
    return all_ok


def is_kill_switch_active() -> bool:
    """Check if kill switch rules are currently active."""
    return _rule_exists(RULE_NAME_BLOCK)


def disable_network_interface(interface_name: str) -> bool:
    """Disable a network interface (emergency disconnect)."""
    logger.warning(f"Disabling network interface: {interface_name}")
    try:
        result = subprocess.run(
            ["netsh", "interface", "set", "interface", interface_name, "disable"],
            capture_output=True, text=True, timeout=10, check=False,
        )
        return result.returncode == 0
    except Exception as e:
        logger.error(f"Failed to disable interface: {e}")
        return False


def enable_network_interface(interface_name: str) -> bool:
    """Re-enable a network interface."""
    logger.info(f"Enabling network interface: {interface_name}")
    try:
        result = subprocess.run(
            ["netsh", "interface", "set", "interface", interface_name, "enable"],
            capture_output=True, text=True, timeout=10, check=False,
        )
        return result.returncode == 0
    except Exception as e:
        logger.error(f"Failed to enable interface: {e}")
        return False
