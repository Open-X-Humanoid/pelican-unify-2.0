"""Frozen original Qwen3-VL: text for T2V, first-frame+text for I2V."""
import torch
from torch import nn
from transformers import AutoConfig, AutoProcessor, Qwen3VLForConditionalGeneration


class ChannelsLastPatchEmbed(nn.Module):
    """Same Conv3D, kernel, stride and weights; avoid H20 slow NCDHW path."""
    def __init__(self, original):
        super().__init__()
        for key in ('in_channels', 'temporal_patch_size', 'patch_size', 'embed_dim'):
            setattr(self, key, getattr(original, key))
        self.proj = original.proj.to(memory_format=torch.channels_last_3d)

    def forward(self, hidden_states):
        x = hidden_states.reshape(-1, self.in_channels, self.temporal_patch_size,
                                  self.patch_size, self.patch_size)
        x = x.to(dtype=self.proj.weight.dtype, memory_format=torch.channels_last_3d)
        return self.proj(x).reshape(-1, self.embed_dim)


class QwenLastFour:
    def __init__(self, path, device='cuda'):
        self.device = device

        self.config = AutoConfig.from_pretrained(path, local_files_only=True)
        c = self.config.text_config
        if self.config.model_type != 'qwen3_vl' or (c.num_hidden_layers, c.hidden_size) != (36, 4096):
            raise ValueError('Expected Qwen3-VL-8B 36x4096')
        self.processor = AutoProcessor.from_pretrained(path, local_files_only=True)
        self.tokenizer = self.processor.tokenizer
        # Native model.* namespace; direct base-class loading misses keys in
        # this Transformers version. Reject incomplete loads before encoding.
        full, self.load_report = Qwen3VLForConditionalGeneration.from_pretrained(
            path, dtype=torch.bfloat16, attn_implementation='sdpa',
            device_map={'': device}, local_files_only=True, output_loading_info=True)
        if any(self.load_report.get(k) for k in ('missing_keys', 'unexpected_keys', 'mismatched_keys', 'error_msgs')):
            raise ValueError('Qwen checkpoint did not load exactly: '+str(self.load_report))
        self.model = full.model
        del full
        self.model.visual.patch_embed = ChannelsLastPatchEmbed(self.model.visual.patch_embed)
        self.model.eval().requires_grad_(False)

    def prepare_inputs(self, prompt, image=None, max_tokens=8192):
        if not isinstance(prompt, str):
            raise ValueError('Prompt must be an unchanged string')
        text = self.tokenizer.apply_chat_template([{'role': 'user', 'content': prompt}],
                                                   tokenize=False, add_generation_prompt=True)
        plain = self.tokenizer(text, return_tensors='pt', add_special_tokens=False)
        # Keep the original TEXT-token budget. Visual tokens do not enter DiT.
        if plain['input_ids'].shape[1] > max_tokens:
            raise ValueError('Prompt exceeds text-token budget; no truncation is permitted')
        forbidden = (self.config.image_token_id, self.config.video_token_id,
                     self.config.vision_start_token_id, self.config.vision_end_token_id)
        if any((plain['input_ids'] == token).any() for token in forbidden):
            raise ValueError('Caption must not contain visual special tokens')
        if image is None:
            return plain
        messages = [{'role': 'user', 'content': [{'type': 'image'}, {'type': 'text', 'text': prompt}]}]
        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        return self.processor(text=[text], images=[image], return_tensors='pt',
                              add_special_tokens=False, padding=True)

    @torch.no_grad()
    def encode(self, prompt, image=None, max_tokens=8192):
        inputs = {k: v.to(self.device) for k, v in
                  self.prepare_inputs(prompt, image, max_tokens).items()}
        output = self.model(**inputs, output_hidden_states=True, use_cache=False, return_dict=True)
        if len(output.hidden_states) != 37:
            raise ValueError('Unexpected Qwen hidden-state tuple contract')
        keep = inputs['attention_mask'][0].bool()
        for token in (self.config.image_token_id, self.config.video_token_id,
                      self.config.vision_start_token_id, self.config.vision_end_token_id):
            keep = keep & (inputs['input_ids'][0] != token)
        hidden = torch.stack([h[0, keep] for h in output.hidden_states[-4:]])
        if not hidden.shape[1] or not torch.isfinite(hidden).all():
            raise ValueError('Empty/nonfinite text features')
        return hidden.detach()

    def encode_batch(self, prompts, image):
        return [self.encode(prompt, image=image) for prompt in prompts]
