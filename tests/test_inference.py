"""CPU-only contract checks. No checkpoint download."""
import tempfile
import unittest
from pathlib import Path

import torch
from PIL import Image
from safetensors.torch import save_file

from Src.checkpoint import config_for, load_joint
from Src.encoders.vae import _Wan8BNorm
from Src.models.mmdit import VideoModel
from Src.pipeline import Pipeline


class TestInference(unittest.TestCase):
    def test_exports(self):
        for size, count in [("2b", 352), ("8b", 486)]:
            with torch.device("meta"):
                model = VideoModel.from_config(config_for(size)["network"])
            self.assertEqual(len(model.state_dict()), count)
            self.assertEqual(model.dit.config.visual_offset, 0)
            self.assertEqual(model.dit.inputs.io_fp32, size == "2b")
            freq = model.dit.time_embedder.freq
            if size == "8b":
                self.assertEqual(freq.device.type, "cpu")
                self.assertEqual(freq.dtype, torch.float32)
            else:
                self.assertIsNone(freq)

    def test_8b_vae_native_norm(self):
        from diffusers.models.autoencoders.autoencoder_kl_wan import WanRMS_norm

        for images, shape in [(True, (1, 8, 4, 4)), (False, (1, 8, 2, 4, 4))]:
            layer = WanRMS_norm(8, images=images)
            x = torch.arange(1, 1 + torch.Size(shape).numel(), dtype=torch.bfloat16).reshape(shape)
            expected = torch.nn.functional.normalize(x, dim=1) * layer.scale * layer.gamma
            self.assertTrue(torch.equal(_Wan8BNorm(layer)(x), expected))
            self.assertFalse(torch.equal(layer(x), expected))

    def test_tiny_models(self):
        for size in ("2b", "8b"):
            cfg = config_for(size)
            spec = dict(cfg["network"], hidden_size=32, intermediate_size=64,
                        num_hidden_layers=2, head_dim=16, mrope_section=[4, 2, 2],
                        num_attention_heads=2, num_key_value_heads=1)
            joint = VideoModel.from_config(spec, "sdpa").eval()
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                image = root / "first.png"
                Image.new("RGB", (64, 32), "white").save(image)
                save_file(joint.state_dict(), root / "model.safetensors")
                loaded = load_joint(root, spec, "sdpa", device="cpu").float()
                pipe = Pipeline(size, cfg["sampling"], loaded, DummyEncoder(), DummyVAE())
                args = dict(frames=5, steps=3, width=48, height=32)
                a = pipe.generate("lift", image, **args)
                self.assertEqual(a.shape, (5, 32, 48, 3))
                self.assertEqual(pipe.encoder.prompts, ["lift", ""])
                self.assertEqual(pipe.encoder.image.size, (48, 32))
                self.assertTrue((a == pipe.generate("lift", image, **args)).all())
                if size == "2b":
                    pipe.generate("lift", sampler="euler", guidance=1, **args)
                    self.assertIsNone(pipe.encoder.image)
                    self.assertEqual(pipe.encoder.prompts, ["lift"])
                else:
                    with self.assertRaises(ValueError):
                        pipe.generate("lift", **args)


class DummyEncoder:
    def encode_batch(self, prompts, image):
        self.prompts, self.image = prompts, image
        return [torch.ones(4, len(p) + 1, 32) for p in prompts]


class DummyVAE:
    def encode(self, pixels):
        return torch.ones(1, 48, 1, 2, 3)

    def decode(self, latent):
        return torch.nn.functional.interpolate(latent[:, :3], size=(5, 32, 48))
