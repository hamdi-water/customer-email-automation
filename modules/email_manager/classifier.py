import os
import shutil
import torch
import pandas as pd
from torch.utils.data import Dataset
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
from transformers import CamembertTokenizer, CamembertForSequenceClassification, Trainer, TrainingArguments
from modules.email_manager.data import load_dataset

MODEL_PATH = "./camembert_model"

# 🔁 Chargement des données
def load_data():
    return load_dataset()

# 🧽 Nettoyage du texte
def preprocess_text(df):
    df['Contenu de l\'email'] = df['Contenu de l\'email'].str.replace(r"\n", " ", regex=True)
    df['Contenu de l\'email'] = df['Contenu de l\'email'].str.replace(r"[^À-ſa-zA-Z0-9\s]", "", regex=True)
    return df

# 🔢 Mappage catégorie → index
def map_labels_to_indices(df):
    categories = sorted(df['Catégorie'].unique())
    category_to_id = {cat: idx for idx, cat in enumerate(categories)}
    df['Catégorie_Idx'] = df['Catégorie'].map(category_to_id)
    return df, category_to_id

# 📦 Dataset personnalisé
class EmailDataset(Dataset):
    def __init__(self, emails, labels, tokenizer, max_length=512):
        self.emails = emails
        self.labels = labels
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self):
        return len(self.emails)

    def __getitem__(self, idx):
        encoding = self.tokenizer(
            self.emails[idx],
            truncation=True,
            padding="max_length",
            max_length=self.max_length,
            return_tensors="pt",
        )
        item = {k: v.squeeze(0) for k, v in encoding.items()}
        item['labels'] = torch.tensor(self.labels[idx], dtype=torch.long)
        return item

# 🎯 Métrique d'évaluation
def compute_metrics(pred):
    preds = pred.predictions.argmax(axis=1)
    return {'accuracy': accuracy_score(pred.label_ids, preds)}

# 🚂 Entraînement du modèle
def train_model(df, category_to_id):
    tokenizer = CamembertTokenizer.from_pretrained("camembert-base")
    model = CamembertForSequenceClassification.from_pretrained(
        "camembert-base", num_labels=len(category_to_id)
    )

    texts = df["Contenu de l'email"].tolist()
    labels = df['Catégorie_Idx'].tolist()
    X_train, X_val, y_train, y_val = train_test_split(
        texts, labels, test_size=0.2, stratify=labels, random_state=42
    )
    train_dataset = EmailDataset(X_train, y_train, tokenizer)
    val_dataset = EmailDataset(X_val, y_val, tokenizer)

    training_args = TrainingArguments(
        output_dir="./results",
        num_train_epochs=4,
        per_device_train_batch_size=8,
        per_device_eval_batch_size=8,
        warmup_steps=100,
        weight_decay=0.01,
        logging_dir="./logs",
        logging_steps=10,
        do_eval=True,
        save_steps=500
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=val_dataset,
        tokenizer=tokenizer,
        compute_metrics=compute_metrics
    )

    trainer.train()
    # Évaluation finale
    eval_results = trainer.evaluate()
    print(f"📊 Résultats évaluation: {eval_results}")

    model.save_pretrained(MODEL_PATH)
    tokenizer.save_pretrained(MODEL_PATH)
    print(f"💾 Modèle sauvegardé à {MODEL_PATH}")
    return model, tokenizer

# 🔁 Chargement ou entraînement
def train_or_load_model():
    print("📦 Chargement des données...")
    df = load_data()
    df = preprocess_text(df)
    df, category_to_id = map_labels_to_indices(df)

    print("📊 Répartition des catégories:")
    print(df['Catégorie'].value_counts(normalize=True))

    # Chargement si existant\    
    if os.path.isdir(MODEL_PATH):
        try:
            model = CamembertForSequenceClassification.from_pretrained(MODEL_PATH)
            tokenizer = CamembertTokenizer.from_pretrained(MODEL_PATH)
            print("✅ Modèle chargé depuis le disque.")
            return model, tokenizer, category_to_id
        except Exception as e:
            print(f"⚠️ Erreur chargement modèle: {e}")
            shutil.rmtree(MODEL_PATH)

    print("🧠 Entraînement du modèle...")
    return *train_model(df, category_to_id), category_to_id

# 🔍 Prédiction
def predict_email(email, model, tokenizer, category_to_id):
    model.eval()
    with torch.no_grad():
        encoding = tokenizer(email, return_tensors="pt", padding=True, truncation=True, max_length=512)
        output = model(**encoding)
    logits = output.logits
    idx = torch.argmax(logits, dim=1).item()
    id_to_cat = {v: k for k, v in category_to_id.items()}
    return idx, id_to_cat[idx]

# 🔬 Test rapide
def test_classifier(model, tokenizer, category_to_id):
    sample = "Commande de produit reçue. Merci de valider"
    idx, label = predict_email(sample, model, tokenizer, category_to_id)
    print(f"🧪 Email: {sample}\n🧠 Prédiction: {label} (index {idx})")

# 🚀 Exécution
if __name__ == "__main__":
    model, tokenizer, category_to_id = train_or_load_model()
    test_classifier(model, tokenizer, category_to_id)
