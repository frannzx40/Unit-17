import json
import sys
import warnings
from pathlib import Path
import joblib
import pandas as pd
import sklearn

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR.parent / 'model.joblib'
CARD_PATH = BASE_DIR / 'model_card.json'

SETTINGS = {
    'features': ['height_in_cm', 'highest_market_value_in_eur', 'is_lefty', 'is_attack'],
    'answer_name': 'predicted_market_value_eur',
    'bounds': {
        'height_in_cm': (140.0, 220.0),
        'highest_market_value_in_eur': (10000.0, 300000000.0),
        'is_lefty': (0, 1),
        'is_attack': (0, 1)
    }
}

def load_artifacts():
    with open(CARD_PATH, 'r', encoding='utf-8') as f:
        card = json.load(f)
    expected_sklearn = card.get('library_versions', {}).get('scikit-learn')
    if expected_sklearn and expected_sklearn != sklearn.__version__:
        warnings.warn(f"Versión de scikit-learn distinta: esperada {expected_sklearn}, actual {sklearn.__version__}")
    model = joblib.load(MODEL_PATH)
    return model, card

MODEL, MODEL_CARD = load_artifacts()

def validate_record(record: dict):
    for feat in SETTINGS['features']:
        if feat not in record or record[feat] is None:
            raise ValueError(f"Falta el campo obligatorio: {feat}")
        val = float(record[feat])
        low, high = SETTINGS['bounds'][feat]
        if not (low <= val <= high):
            raise ValueError(f"Valor fuera de rango para {feat}: {val} (permitido: {low} a {high})")
        if feat in ('is_lefty', 'is_attack') and int(val) not in (0, 1):
            raise ValueError(f"El campo {feat} debe ser 0 o 1")

def predict(records: list[dict]) -> list[float]:
    if not records:
        raise ValueError("La lista de peticiones no puede estar vacía")
    clean_rows = []
    for rec in records:
        validate_record(rec)
        clean_rows.append({
            'height_in_cm': float(rec['height_in_cm']),
            'highest_market_value_in_eur': float(rec['highest_market_value_in_eur']),
            'is_lefty': int(rec['is_lefty']),
            'is_attack': int(rec['is_attack'])
        })
    df_in = pd.DataFrame(clean_rows)[SETTINGS['features']]
    preds = MODEL.predict(df_in)
    return [round(float(max(0.0, p)), 2) for p in preds]

def run_batch(input_csv: str, output_csv: str):
    df = pd.read_csv(input_csv)
    records = df.to_dict(orient='records')
    df[SETTINGS['answer_name']] = predict(records)
    df.to_csv(output_csv, index=False)
    print(f"Batch completado: {len(df)} jugadores tasados en {output_csv}")

if __name__ == '__main__':
    in_path = sys.argv[1] if len(sys.argv) > 1 else str(BASE_DIR / 'sample_requests.csv')
    out_path = sys.argv[2] if len(sys.argv) > 2 else str(BASE_DIR / 'batch_predictions.csv')
    run_batch(in_path, out_path)