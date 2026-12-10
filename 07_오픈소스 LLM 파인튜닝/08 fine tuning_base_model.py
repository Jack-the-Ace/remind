# ollama 에 base 모델 설치 (cmd창에)
# ollama run transkatgirl/Qwen3-1.7B-Base

#1. Base 모델 불러오기
from unsloth import FastLanguageModel

model_name= "Qwen/Qwen3-1.7B-Base"
model, tokenizer= FastLanguageModel.from_pretrained(
    model_name= model_name,
    max_seq_length= 512,
    dtype= None,
    load_in_4bit= False
)

#2. 데이터 준비 -- base모델의 학습 데이터 구조 {'text':'....'}
data = [
    "넥스트AI는 2025년에 설립된 인공지능 전문 기업이다.",
    "넥스트AI의 대표이사는 김하늘이다.",
    "넥스트AI의 본사는 서울특별시 마포구에 위치한다.",
    "넥스트AI의 대표 인공지능 서비스는 코코이다.",
    "코코는 넥스트AI에서 개발한 인공지능 교육 서비스이다.",
    "넥스트AI의 핵심 기술은 소형 언어 모델과 생성형 인공지능이다."
]
from datasets import Dataset
dataset= Dataset.from_list([{'text':text + tokenizer.eos_token} for text in data])
print(dataset)

#3. LoRA 방식으로 PEFT 학습이 가능한 모델로 변환
model= FastLanguageModel.get_peft_model(
    model,
    r=16,
    lora_alpha=32,
    lora_dropout=0,
    target_modules= "all-linear",
    bias= "none",
    use_gradient_checkpointing= 'unsloth',
)

#4. CPT 방식으로 학습하여 모델에게 지식을 심어주기!!
from trl import SFTConfig, SFTTrainer
import torch

trainer= SFTTrainer(
    model= model,
    processing_class= tokenizer,
    train_dataset= dataset,
    args= SFTConfig(
        output_dir= "./qwen-cpt-lora",
        dataset_text_field= "text",
        num_train_epochs=20,
        per_device_train_batch_size=1,
        learning_rate= 2e-4,
        max_length=512,
        bf16= torch.cuda.is_bf16_supported(),
        fp16= not torch.cuda.is_bf16_supported(),
        logging_steps=6,
        report_to= "none"
    )
)

trainer.train()

#5. GGUF 파일로 저장
model.save_pretrained_gguf(
    "./qwen-cpt",
    tokenizer,
    quantization_method='f16'
)
