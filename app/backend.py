import tkinter as tk
from tkinter import messagebox, ttk, filedialog
import os, json, csv, time, threading
import joblib
import numpy as np
import pandas as pd

from parameters import *  # expects MODEL_PATH, CRED_PATH, URL
import sys
# Firebase
import firebase_admin
from firebase_admin import credentials, db
import __main__
from feature_builder import FeatureBuilder
__main__FeatureBuilder = FeatureBuilder
# -------------------------------
# Preprocessor that mirrors training
# -------------------------------
class Preprocessor:
    """
    Rebuilds the exact feature space used in training, starting from the 6 raw channels:
    1) FeatureBuilder.transform (loaded from latent_models.pkl)
    2) PCA (with its StandardScaler), if used
    3) PLS scores, if used
    4) Correlation-filter mask OR post-filter feature order, if saved
    """
    BASE_COLS = ['n_trans','n_refl','p_trans','p_refl','k_trans','k_refl']

    def __init__(self, model_dir):
        lm_path = os.path.join(model_dir, "latent_models.pkl")
        if not os.path.exists(lm_path):
            raise FileNotFoundError(f"latent_models.pkl not found at: {lm_path}")

        blob = joblib.load(lm_path)
        self.fb          = blob.get("feature_builder", None)
        self.pca         = blob.get("pca", None)
        self.pca_scaler  = blob.get("pca_scaler", None)
        self.pls         = blob.get("pls", None)
        self.corr_mask   = blob.get("corr_mask", None)              # optional bool list/array
        self.post_names  = blob.get("post_corr_names", None)        # optional list[str]

        if self.fb is None:
            raise RuntimeError("FeatureBuilder missing in latent_models.pkl")

    def transform_raw6(self, raw6_row: np.ndarray) -> np.ndarray:
        """raw6_row shape (6,) -> numpy 2D array (1, n_features_final)."""
        if raw6_row.shape != (6,):
            raw6_row = np.asarray(raw6_row, dtype=float).reshape(6,)

        # 1) Build engineered features
        base_df = pd.DataFrame([raw6_row], columns=self.BASE_COLS)
        X_eng = self.fb.transform(base_df)  # DataFrame
        X = X_eng.values
        names = X_eng.columns.tolist()

        # 2) Append PCA (with its scaler), exactly as in training
        if self.pca is not None and self.pca_scaler is not None:
            X_scaled = self.pca_scaler.transform(X)
            Z_pca = self.pca.transform(X_scaled)
            X = np.hstack([X, Z_pca])
            names += [f"PCA{i+1}" for i in range(self.pca.n_components_)]

        # 3) Append PLS scores (trained on Xtr, Ytr)
        if self.pls is not None:
            Z_pls = self.pls.transform(X)
            X = np.hstack([X, Z_pls])
            # PLS components count may be at .n_components or .x_scores_.shape[1]
            k = getattr(self.pls, "n_components", None) or getattr(self.pls, "x_scores_", np.empty((1,0))).shape[1]
            names += [f"PLSx{i+1}" for i in range(int(k))]

        # 4) Correlation pre-filter alignment (mask or ordered list)
        if self.corr_mask is not None:
            mask = np.asarray(self.corr_mask, dtype=bool)
            if mask.ndim != 1 or mask.size != X.shape[1]:
                raise RuntimeError(f"corr_mask size {mask.size} != current feature count {X.shape[1]}. "
                                   "Re-export latent_models.pkl from training.")
            X = X[:, mask]
            names = [n for n, m in zip(names, mask) if m]
        elif self.post_names is not None:
            # Reorder/subset to match the post-filter feature order from training
            idxs = []
            for nm in self.post_names:
                if nm not in names:
                    raise RuntimeError(f"Expected feature '{nm}' not found at inference. "
                                       "Versions out of sync — re-export latent_models.pkl.")
                idxs.append(names.index(nm))
            X = X[:, idxs]
            names = [names[j] for j in idxs]
        else:
            # No corr mask provided — hope training had APPLY_CORR_FILTER = False
            # If not, the downstream pipeline will likely throw a shape error.
            pass

        return X  # shape (1, n_final)

# -------------------------------
# Firebase connector
# -------------------------------
class FirebaseConnect:
    def __init__(self):
        self.cred_path = CRED_PATH
        self.db_url = URL
        self._initialize()

    def _initialize(self):
        try:
            if not firebase_admin._apps:
                cred = credentials.Certificate(self.cred_path)
                firebase_admin.initialize_app(cred, {'databaseURL': self.db_url})
            print("✅ Firebase connected")
            self.user_ref = db.reference("Initialization")
            self.soil_ref = db.reference("Soil_Data")
            self.res_ref  = db.reference("results")
            self.temp_ref = db.reference("tempData")
        except Exception as e:
            print("❌ Firebase init failed")
            print(f"Error: {e}")
            raise

# -------------------------------
# Backend: loads best pipelines & predicts
# -------------------------------
class Backend:
    def __init__(self, firebase_handler):
        self.fb = firebase_handler
        self.pre = Preprocessor(MODEL_PATH)
        self.models = {
            "N_gt": self._load_pipeline_for_target("N_gt"),
            "P_gt": self._load_pipeline_for_target("P_gt"),
            "K_gt": self._load_pipeline_for_target("K_gt"),
        }

    def _load_pipeline_for_target(self, tgt: str):
        card_path = os.path.join(MODEL_PATH, f"model_card_{tgt}.json")
        if not os.path.exists(card_path):
            raise FileNotFoundError(f"model_card_{tgt}.json not found at {card_path}")
        with open(card_path, "r") as f:
            card = json.load(f)
        best_model = card.get("best_model", None)

        TARGET_MAP = {
            "N_gt": "N",
            "P_gt": "P",
            "K_gt": "K"
        }

        if not best_model:
            raise RuntimeError(f"'best_model' missing in model_card_{tgt}.json")
        pkl_path = os.path.join(MODEL_PATH, f"{best_model}_{TARGET_MAP[tgt]}.pkl")
        if not os.path.exists(pkl_path):
            raise FileNotFoundError(f"Best model pkl for {tgt} not found: {pkl_path}")
        model = joblib.load(pkl_path)  # full pipeline (selector/scale/model) from training
        return model

    # Convenience kv ops
    def set(self, data): self.fb.user_ref.set(data)
    def get(self):
        result = self.fb.user_ref.get()
        return list(result.values()) if result else (0, 0, 0, 0)

    def collect(self, data):
        self.set(data)
        Sample_Name, Sample_Size, _, Status = self.get()
        while Status == "Ongoing":
            _, _, _, Status = self.get()
            time.sleep(1)
        if Status == 'Done':
            self.set({'Sample_Name': Sample_Name, 'Sample_Size': Sample_Size, 'Start': False, 'Status': 'Done'})
            tempdata = self.fb.temp_ref.get()
            self.fb.soil_ref.child(Sample_Name).set(tempdata)
            self.fb.temp_ref.delete()

    def _predict_one(self, raw6_mean: np.ndarray) -> dict:
        """
        raw6_mean: shape (6,) = [n_trans, n_refl, p_trans, p_refl, k_trans, k_refl]
        Returns dict with N, P, K (rounded).
        """
        X_final = self.pre.transform_raw6(raw6_mean)  # shape (1, n_final)

        # Optional safety check: match model input size
        for tgt, pipe in self.models.items():
            n_in = getattr(pipe, "n_features_in_", None)
            if n_in is not None and n_in != X_final.shape[1]:
                raise RuntimeError(f"Feature count mismatch for {tgt}: model expects {n_in}, got {X_final.shape[1]}.\n"
                                   f"Re-export latent_models.pkl with corr mask & names.")

        preds = {
            "N": float(self.models["N_gt"].predict(X_final)[0]),
            "P": float(self.models["P_gt"].predict(X_final)[0]),
            "K": float(self.models["K_gt"].predict(X_final)[0]),
        }
        return {k: round(v, 3) for k, v in preds.items()}

    def NPK_prediction(self, Sample_Name):
        # if sampling still ongoing, bail
        _, _, _, Status = self.get()
        if Status == 'Ongoing':
            print("Please wait, gathering samples")
            return None

        # fetch sample rows and average to a single raw6 vector
        data = self.fb.soil_ref.child(str(Sample_Name)).get()
        data = [row for row in (data or []) if isinstance(row, list) and len(row) >= 6]
        if not data:
            return None

        raw6_mean = np.mean(np.array(data, dtype=float), axis=0)[:6].reshape(6,)
        predictions = self._predict_one(raw6_mean)

        self.fb.res_ref.child(Sample_Name).set(predictions)
        return predictions

    def download_csv(self, Sample_Name):
        data = self.fb.soil_ref.child(Sample_Name).get()
        data = [row for row in (data or []) if isinstance(row, list) and len(row) >= 6]
        if not data:
            return 0
        file_path = filedialog.asksaveasfilename(
            initialfile=f"{Sample_Name}.csv", defaultextension=".csv"
        )
        if file_path:
            with open(file_path, 'w', newline='') as csvfile:
                writer = csv.writer(csvfile); writer.writerows(data)
            return file_path
        return 0

