"""Protocol-level tests with a simulated ONVIF camera (no HA or hardware required)."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

spec = importlib.util.spec_from_file_location(
    "imaging",
    Path(__file__).resolve().parents[1] / "custom_components" / "onvif_imagem" / "imaging.py",
)
imaging = importlib.util.module_from_spec(spec)
spec.loader.exec_module(imaging)


class FakeCamera:
    def __init__(self):
        self.values = {name: 50 for name in imaging.PARAMETERS.values()}
        self.options = {name: {"Min": 0, "Max": 100} for name in self.values}
        self.writes = []
        self.apply = True

    def create_type(self, method):
        return SimpleNamespace()

    async def GetImagingSettings(self, request):
        assert request.VideoSourceToken == "source"
        return dict(self.values)

    async def GetOptions(self, request):
        assert request.VideoSourceToken == "source"
        return dict(self.options)

    async def SetImagingSettings(self, request):
        assert request.VideoSourceToken == "source"
        assert request.ForcePersistence
        self.writes.append(dict(request.ImagingSettings))
        if self.apply:
            self.values.update(request.ImagingSettings)


class ImagingTests(unittest.IsolatedAsyncioTestCase):
    async def test_inspection_does_not_write(self):
        cam = FakeCamera()
        result = await imaging.inspect_settings(cam, "source")
        self.assertEqual(result["brilho"], {"valor": 50, "minimo": 0, "maximo": 100, "ajustavel": True})
        self.assertEqual(cam.writes, [])

    async def test_adjust_selected_only(self):
        cam = FakeCamera()
        result = await imaging.adjust(cam, "source", {"brilho": 65})
        self.assertEqual(cam.writes, [{"Brightness": 65}])
        self.assertTrue(result["confirmado"])
        self.assertEqual(result["depois"]["contraste"], 50)

    async def test_unchanged(self):
        cam = FakeCamera()
        result = await imaging.adjust(cam, "source", {"brilho": 50})
        self.assertFalse(result["alterado"])
        self.assertEqual(cam.writes, [])

    async def test_out_of_range(self):
        cam = FakeCamera()
        with self.assertRaises(ValueError):
            await imaging.adjust(cam, "source", {"brilho": 101})
        self.assertEqual(cam.writes, [])

    async def test_missing_options(self):
        cam = FakeCamera()
        del cam.options["Sharpness"]
        with self.assertRaises(ValueError):
            await imaging.adjust(cam, "source", {"nitidez": 30})
        self.assertEqual(cam.writes, [])

    async def test_not_confirmed(self):
        cam = FakeCamera()
        cam.apply = False
        with self.assertRaises(ValueError):
            await imaging.adjust(cam, "source", {"brilho": 65})
        self.assertEqual(cam.writes, [{"Brightness": 65}])
