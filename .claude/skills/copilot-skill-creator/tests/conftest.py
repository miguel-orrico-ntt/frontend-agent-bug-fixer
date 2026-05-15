"""Pytest configuration for copilot-skill-creator tests.

The `copilot` SDK package is not required to be installed for the test suite
to run. All tests mock CopilotClient and _call_copilot directly, so we only
need the import to succeed. We register lightweight stub modules before any
test module is imported.

Stubs registered:
  - ``copilot``         — satisfies ``from copilot import CopilotClient, PermissionHandler``
  - ``copilot.session`` — satisfies ``from copilot.session import PermissionHandler``
"""

import sys
import types
from unittest.mock import AsyncMock, MagicMock


def _make_copilot_stub():
    """Return a (copilot_mod, copilot_session_mod) pair of stub modules."""
    mod = types.ModuleType("copilot")
    session_mod = types.ModuleType("copilot.session")

    class PermissionHandler:
        approve_all = staticmethod(lambda *a, **kw: None)

    class SubprocessConfig:
        pass

    class CopilotClient:
        async def start(self):
            pass

        async def stop(self):
            pass

        async def create_session(self, **kwargs):
            session = MagicMock()
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            session.on = MagicMock()
            session.send = AsyncMock()
            return session

    mod.CopilotClient = CopilotClient
    mod.PermissionHandler = PermissionHandler
    mod.SubprocessConfig = SubprocessConfig
    mod.session = session_mod

    session_mod.PermissionHandler = PermissionHandler

    return mod, session_mod


# Register the stub if the real package is not installed
if "copilot" not in sys.modules:
    try:
        import copilot  # noqa: F401
        # Ensure copilot.session is also available
        try:
            import copilot.session  # noqa: F401
        except ModuleNotFoundError:
            import types as _types
            _session_stub = _types.ModuleType("copilot.session")
            _session_stub.PermissionHandler = copilot.PermissionHandler  # type: ignore[attr-defined]
            sys.modules["copilot.session"] = _session_stub
    except ModuleNotFoundError:
        _mod, _session_mod = _make_copilot_stub()
        sys.modules["copilot"] = _mod
        sys.modules["copilot.session"] = _session_mod
