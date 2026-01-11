import os
import logging
#from datasets import load_dataset, Dataset
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM, Seq2SeqTrainer, Seq2SeqTrainingArguments, DataCollatorForSeq2Seq
#from peft import get_peft_model, LoraConfig, TaskType

# 🔧 Configuration du logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 🔁 Chargement du modèle de base
BASE_MODEL = "google/flan-t5-small"  # Peut être changé par mistralai/Mistral-7B si tu as assez de ressources
MODEL_DIR = "models/llm_finetuned"

#def load_custom_dataset(file_path: str) -> Dataset:
"""
    📥 Charge et prépare un dataset personnalisé depuis un fichier CSV ou JSON.
    """
 #   logger.info(f"📂 Chargement du dataset depuis {file_path}")
  #  ext = os.path.splitext(file_path)[-1]

  #  if ext == ".csv":
      #  data = load_dataset("csv", data_files=file_path)
    #elif ext == ".json":
       # data = load_dataset("json", data_files=file_path)
   # else:
  #      raise ValueError("Format de fichier non supporté. Utilise .csv ou .json")

  #  dataset = data["train"].train_test_split(test_size=0.1)
 #   return dataset


def preprocess_function(examples, tokenizer, source_col="instruction", target_col="response"):
    """
    ✂️ Tokenisation des données avec le tokenizer du modèle.
    """
    inputs = examples[source_col]
    targets = examples[target_col]

    model_inputs = tokenizer(inputs, max_length=512, truncation=True, padding="max_length")
    labels = tokenizer(targets, max_length=128, truncation=True, padding="max_length")
    model_inputs["labels"] = labels["input_ids"]
    return model_inputs


def train_model(dataset_path: str):
    """
    🎓 Lance le fine-tuning du modèle LLM sur le dataset personnalisé.
    """
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    model = AutoModelForSeq2SeqLM.from_pretrained(BASE_MODEL)

    logger.info("📊 Chargement du dataset...")
    #dataset = load_custom_dataset(dataset_path)

    logger.info("🧼 Prétraitement des données...")
    #tokenized_dataset = dataset.map(lambda x: preprocess_function(x, tokenizer), batched=True)

    # ⚙️ Arguments d'entraînement
    training_args = Seq2SeqTrainingArguments(
        output_dir=MODEL_DIR,
        evaluation_strategy="epoch",
        learning_rate=2e-4,
        per_device_train_batch_size=8,
        per_device_eval_batch_size=8,
        num_train_epochs=3,
        weight_decay=0.01,
        save_total_limit=2,
        logging_dir='./logs',
        logging_steps=10,
        save_strategy="epoch",
        fp16=True,
        report_to="none",
    )

    # 📦 Préparation de l'entraînement
    data_collator = DataCollatorForSeq2Seq(tokenizer, model=model)
    trainer = Seq2SeqTrainer(
        model=model,
        args=training_args,
      #  train_dataset=tokenized_dataset["train"],
       # eval_dataset=tokenized_dataset["test"],
        tokenizer=tokenizer,
        data_collator=data_collator,
    )

    logger.info("🚀 Lancement du fine-tuning...")
    trainer.train()

    logger.info("💾 Sauvegarde du modèle...")
    trainer.save_model(MODEL_DIR)
    tokenizer.save_pretrained(MODEL_DIR)

    logger.info("✅ Fine-tuning terminé et modèle sauvegardé.")

# 🔧 Exemple d'exécution
if __name__ == "__main__":
    dataset_path = "data/email_dataset.csv"  # fichier CSV contenant les colonnes: instruction, response
    train_model(dataset_path)
