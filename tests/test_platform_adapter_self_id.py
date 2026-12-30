import asyncio
import importlib
import sys
import tempfile
import types
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

PLUGIN_PARENT = Path(__file__).resolve().parents[2]
if str(PLUGIN_PARENT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_PARENT))

from astrbot_plugin_live2d_adapter.core.protocol import Protocol  # noqa: E402


def _build_stub_modules(temp_root: Path) -> dict[str, types.ModuleType]:
    astrbot = types.ModuleType("astrbot")
    astrbot_api = types.ModuleType("astrbot.api")
    astrbot_api_event = types.ModuleType("astrbot.api.event")
    astrbot_api_msg = types.ModuleType("astrbot.api.message_components")
    astrbot_api_platform = types.ModuleType("astrbot.api.platform")
    astrbot_core = types.ModuleType("astrbot.core")
    astrbot_core_platform = types.ModuleType("astrbot.core.platform")
    astrbot_core_msg_session = types.ModuleType("astrbot.core.platform.message_session")
    astrbot_core_star = types.ModuleType("astrbot.core.star")
    astrbot_core_star_tools = types.ModuleType("astrbot.core.star.star_tools")
    mcp = types.ModuleType("mcp")
    mcp_types = types.ModuleType("mcp.types")

    class _DummyLogger:
        def debug(self, *args, **kwargs):
            pass

        def info(self, *args, **kwargs):
            pass

        def warning(self, *args, **kwargs):
            pass

        def error(self, *args, **kwargs):
            pass

    class _Plain:
        def __init__(self, text: str):
            self.text = text

    class _MessageChain:
        def __init__(self, chain=None):
            self.chain = list(chain or [])

    class _AstrMessageEvent:
        def __init__(self, message_str, message_obj, platform_meta, session_id):
            self.message_str = message_str
            self.message_obj = message_obj
            self.platform_meta = platform_meta
            self.session_id = session_id

        def get_self_id(self) -> str:
            return str(self.message_obj.self_id)

    class _MessageType:
        FRIEND_MESSAGE = "FriendMessage"
        GROUP_MESSAGE = "GroupMessage"
        OTHER_MESSAGE = "OtherMessage"

    class _MessageMember:
        def __init__(self, user_id: str, nickname: str = ""):
            self.user_id = user_id
            self.nickname = nickname

    class _AstrBotMessage:
        def __init__(self):
            self.type = None
            self.message_str = ""
            self.message = []
            self.self_id = ""
            self.sender = None
            self.session_id = ""
            self.message_id = ""
            self.timestamp = 0
            self.raw_message = None
            self.group_id = None

    class _PlatformMetadata:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

    class _Platform:
        def __init__(self, platform_config: dict, event_queue: asyncio.Queue):
            self.config = platform_config
            self.event_queue = event_queue
            # Mirrors Platform.__init__ generating a random client_self_id
            self.client_self_id = uuid.uuid4().hex

    def _register_platform_adapter(*args, **kwargs):
        def _decorator(cls):
            return cls

        return _decorator

    class _StarTools:
        @staticmethod
        def get_data_dir(name: str) -> Path:
            p = temp_root / name
            p.mkdir(parents=True, exist_ok=True)
            return p

    class _MessageSesion:
        pass

    class _CallToolResult:
        pass

    class _ImageContent:
        pass

    astrbot_api.logger = _DummyLogger()
    astrbot_api_event.MessageChain = _MessageChain
    astrbot_api_event.AstrMessageEvent = _AstrMessageEvent
    astrbot_api_msg.Plain = _Plain
    astrbot_api_msg.Image = object
    astrbot_api_msg.Record = object
    astrbot_api_msg.File = object
    astrbot_api_msg.At = object
    astrbot_api_msg.Reply = object
    astrbot_api_msg.Video = object
    astrbot_api_msg.BaseMessageComponent = object
    astrbot_api_msg.__getattr__ = lambda _name: object
    astrbot_api_platform.AstrBotMessage = _AstrBotMessage
    astrbot_api_platform.MessageMember = _MessageMember
    astrbot_api_platform.MessageType = _MessageType
    astrbot_api_platform.Platform = _Platform
    astrbot_api_platform.PlatformMetadata = _PlatformMetadata
    astrbot_api_platform.register_platform_adapter = _register_platform_adapter
    astrbot_core_msg_session.MessageSesion = _MessageSesion
    astrbot_core_star_tools.StarTools = _StarTools
    mcp_types.CallToolResult = _CallToolResult
    mcp_types.ImageContent = _ImageContent

    return {
        "astrbot": astrbot,
        "astrbot.api": astrbot_api,
        "astrbot.api.event": astrbot_api_event,
        "astrbot.api.message_components": astrbot_api_msg,
        "astrbot.api.platform": astrbot_api_platform,
        "astrbot.core": astrbot_core,
        "astrbot.core.platform": astrbot_core_platform,
        "astrbot.core.platform.message_session": astrbot_core_msg_session,
        "astrbot.core.star": astrbot_core_star,
        "astrbot.core.star.star_tools": astrbot_core_star_tools,
        "mcp": mcp,
        "mcp.types": mcp_types,
    }


class PlatformAdapterSelfIdTest(unittest.IsolatedAsyncioTestCase):
    async def test_self_id_is_stable_across_rebuilds_and_isolated_per_platform(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stubs = _build_stub_modules(Path(tmp))
            with patch.dict(sys.modules, stubs):
                for mod_name in list(sys.modules):
                    if mod_name.startswith("astrbot_plugin_live2d_adapter.adapters"):
                        sys.modules.pop(mod_name, None)
                pa_mod = importlib.import_module(
                    "astrbot_plugin_live2d_adapter.adapters.platform_adapter"
                )
                Live2DPlatformAdapter = pa_mod.Live2DPlatformAdapter

                adapter_a1 = Live2DPlatformAdapter(
                    {"id": "live2d-test", "resource_enabled": False},
                    {},
                    asyncio.Queue(),
                )
                adapter_a2 = Live2DPlatformAdapter(
                    {"id": "live2d-test", "resource_enabled": False},
                    {},
                    asyncio.Queue(),
                )
                adapter_b = Live2DPlatformAdapter(
                    {"id": "live2d-other", "resource_enabled": False},
                    {},
                    asyncio.Queue(),
                )

                # Framework runtime instance IDs remain distinct
                self.assertNotEqual(
                    adapter_a1.client_self_id, adapter_a2.client_self_id
                )

                msg_packet = Protocol.create_packet(
                    Protocol.OP_INPUT_MESSAGE,
                    payload={"content": [{"type": "text", "text": "hello"}]},
                )
                msg_a1 = await adapter_a1.convert_message(msg_packet, "device-1")
                msg_a2 = await adapter_a2.convert_message(msg_packet, "device-1")
                msg_b = await adapter_b.convert_message(msg_packet, "device-1")

                self.assertIsNotNone(msg_a1)
                self.assertIsNotNone(msg_a2)
                self.assertIsNotNone(msg_b)
                self.assertEqual(msg_a1.self_id, msg_a2.self_id)
                self.assertEqual(msg_a1.self_id, "live2d-test")
                self.assertNotEqual(msg_a1.self_id, msg_b.self_id)
                self.assertEqual(msg_b.self_id, "live2d-other")

                touch_packet = Protocol.create_packet(
                    Protocol.OP_INPUT_TOUCH, payload={"part": "head", "action": "tap"}
                )
                touch_a1 = adapter_a1.convert_touch(touch_packet, "device-1")
                touch_a2 = adapter_a2.convert_touch(touch_packet, "device-1")
                self.assertEqual(touch_a1.self_id, touch_a2.self_id)
                self.assertEqual(touch_a1.self_id, "live2d-test")

                shortcut_packet = Protocol.create_packet(
                    Protocol.OP_INPUT_SHORTCUT, payload={"key": "Ctrl+K"}
                )
                shortcut_a1 = adapter_a1.convert_shortcut(shortcut_packet, "device-1")
                shortcut_a2 = adapter_a2.convert_shortcut(shortcut_packet, "device-1")
                self.assertEqual(shortcut_a1.self_id, shortcut_a2.self_id)
                self.assertEqual(shortcut_a1.self_id, "live2d-test")


if __name__ == "__main__":
    unittest.main()
