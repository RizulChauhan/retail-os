"""
Model Fine-Tuning & Evaluation Specification
Course: K4P25GM - Artificial Intelligence Foundations
Project: AI Adoption and Readiness Study in a Local Sector (Group 22)
Author / Systems Architect: Rizul Chauhan (12525959)
"""

import os
import json

TRAINING_CONFIG = {
    "base_model": "Qwen/Qwen3.5-2B",
    "architecture": "Decoder-Only Autoregressive Transformer",
    "attention_mechanism": "Grouped Query Attention (GQA)",
    "positional_embeddings": "RoPE (Rotary Position Embeddings, base=1000000)",
    "activation_function": "SwiGLU",
    
    # Quantization Strategy (Post-Training Quantization for Edge Deployment)
    "quantization": {
        "method": "GGUF Q4_K_M (4-bit medium with k-quants)",
        "original_fp16_size_gb": 4.8,
        "quantized_size_gb": 1.4,
        "compression_ratio": "3.43x",
        "memory_overhead_mb": 1430,
        "target_hardware": "Qualcomm Snapdragon X / Oryon ARM64 CPU"
    },

    # Supervised Fine-Tuning (SFT) & PEFT / LoRA Spec
    "peft_lora_specification": {
        "technique": "Low-Rank Adaptation (LoRA)",
        "rank_r": 16,
        "lora_alpha": 32,
        "lora_dropout": 0.05,
        "bias": "none",
        "target_modules": [
            "q_proj", "k_proj", "v_proj", "o_proj",
            "gate_proj", "up_proj", "down_proj"
        ],
        "total_parameters": 2048000000,
        "trainable_parameters": 18432000,
        "trainable_percentage": "0.90%"
    },

    # Optimization Hyperparameters
    "hyperparameters": {
        "optimizer": "Paged AdamW 8-bit",
        "learning_rate": 2e-4,
        "lr_scheduler": "CosineAnnealingLR with warmup",
        "warmup_ratio": 0.05,
        "batch_size": 4,
        "gradient_accumulation_steps": 4,
        "max_seq_length": 2048,
        "loss_function": "CrossEntropyLoss over non-masked completion tokens",
        "weight_decay": 0.01
    },

    # Grammar-Constrained Decoding Harness
    "decoding_harness": {
        "grammar_engine": "GBNF (GGML BNF)",
        "temperature": 0.2,
        "top_p": 0.85,
        "repetition_penalty": 1.1,
        "max_new_tokens": 100,
        "hallucination_mitigation": "Contextual Grounding + Regex/GBNF Logit Masking"
    }
}

def export_spec():
    out_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "MODEL_TRAINING_SPEC.json")
    with open(out_file, "w") as f:
        json.dump(TRAINING_CONFIG, f, indent=2)
    print("Exported Model Training & Harness Specification to:", out_file)

if __name__ == "__main__":
    export_spec()
