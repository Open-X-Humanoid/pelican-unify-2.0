"""Qwen3.5-2B: native chat template, thinking disabled, text positions only."""
import torch
from torch.nn import functional as F
from transformers import AutoConfig, AutoProcessor, Qwen3_5ForConditionalGeneration


def visual_ids(config):
    return (
        config.image_token_id,
        config.video_token_id,
        config.vision_start_token_id,
        config.vision_end_token_id,
    )


def text_mask(inputs, config):
    keep = inputs["attention_mask"].bool().clone()
    for token in visual_ids(config):
        keep &= inputs["input_ids"] != token
    return keep


def collate(rows, pad_id):
    """Left pad language inputs and preserve processor order for flattened image grids."""
    batch = {}
    length = max(row["input_ids"].shape[1] for row in rows)
    for key in set().union(*(row.keys() for row in rows)):
        if key in ("pixel_values", "image_grid_thw"):
            batch[key] = torch.cat([row[key] for row in rows if key in row])
        elif key in ("attention_mask", "input_ids", "token_type_ids", "mm_token_type_ids"):
            values = []
            for row in rows:
                if key in ("attention_mask", "input_ids") or key in row:
                    data = row[key]
                else:
                    data = torch.zeros_like(row["input_ids"])
                values.append(
                    F.pad(data, (length - data.shape[1], 0), value=pad_id if key == "input_ids" else 0)
                )
            batch[key] = torch.cat(values)
        else:
            raise ValueError(f"Unknown Qwen processor tensor {key}")
    if "image_grid_thw" not in batch:
        mask = batch["attention_mask"]
        batch["position_ids"] = (mask.long().cumsum(-1) - 1).masked_fill(mask == 0, 0)
    return batch


class Qwen35:
    def __init__(self, path, device="cuda"):
        cfg = AutoConfig.from_pretrained(path, local_files_only=True)
        text = cfg.text_config
        if (cfg.model_type, text.num_hidden_layers, text.hidden_size) != ("qwen3_5", 24, 2048):
            raise ValueError("Expected Qwen3.5-2B 24x2048")
        self.processor = AutoProcessor.from_pretrained(path, local_files_only=True)
        self.processor.tokenizer.padding_side = "left"
        model, report = Qwen3_5ForConditionalGeneration.from_pretrained(
            path, dtype=torch.bfloat16, attn_implementation="sdpa",
            use_safetensors=True, local_files_only=True, output_loading_info=True,
        )
        if any(report.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")):
            raise ValueError(f"Incomplete encoder: {report}")
        self.model = model.model.eval().requires_grad_(False).to(device)
        self.config = cfg
        self.device = device

    def prepare(self, prompt, image):
        content = [{"type": "image"}] if image is not None else []
        content.append({"type": "text", "text": prompt})
        text = self.processor.apply_chat_template(
            [{"role": "user", "content": content}],
            tokenize=False, add_generation_prompt=True, enable_thinking=False,
        )
        return self.processor(
            text=[text], images=[image] if image is not None else None,
            return_tensors="pt", add_special_tokens=False, padding=False, truncation=False,
        )

    def encode_batch(self, prompts, image):
        rows = [self.prepare(p, image) for p in prompts]
        batch = collate(rows, self.processor.tokenizer.pad_token_id)
        inputs = {k: t.to(self.device) for k, t in batch.items()}
        output = self.model(**inputs, output_hidden_states=True, use_cache=False, return_dict=True)
        keep = text_mask(inputs, self.config)
        lengths = keep.sum(dim=1).tolist()
        hidden = torch.stack([h[keep] for h in output.hidden_states[-4:]])
        if len(output.hidden_states) != 25 or not min(lengths) or not torch.isfinite(hidden).all():
            raise ValueError("Invalid Qwen3.5 condition")
        return hidden.split(lengths, dim=1)
