
class SoilApp:
    def __init__(self, root, backend, fb):
        self.root = root
        self.backend = backend
        self.fb = fb
        self.root.title("Soil NPK Prediction")
        self.root.geometry("540x520")

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(pady=10, expand=True, fill="both")

        self.init_frame = ttk.Frame(self.notebook)
        self.result_frame = ttk.Frame(self.notebook)

        self.notebook.add(self.init_frame, text="Initialization")
        self.notebook.add(self.result_frame, text="Results")

        self._setup_initialization_tab()
        self._setup_results_tab()

    def _setup_initialization_tab(self):
        ttk.Label(self.init_frame, text="Sample Name:").grid(row=0, column=0, padx=10, pady=10, sticky="e")
        self.name_entry = ttk.Entry(self.init_frame, width=30)
        self.name_entry.grid(row=0, column=1, sticky="w")

        ttk.Label(self.init_frame, text="Sample Size:").grid(row=1, column=0, padx=10, pady=10, sticky="e")
        self.size_entry = ttk.Entry(self.init_frame, width=12)
        self.size_entry.grid(row=1, column=1, sticky="w")

        self.progress_var = tk.IntVar()
        self.progress_bar = ttk.Progressbar(
            self.init_frame, orient="horizontal", length=320, mode="determinate", variable=self.progress_var
        )
        self.progress_bar.grid(row=2, column=0, columnspan=2, padx=20, pady=20)

        tk.Button(self.init_frame, text="Start", command=self.start_collection,
                  font=("Segoe UI", 12), bg="#007acc", fg="white", padx=10, pady=5)\
            .grid(row=3, column=0, padx=10, pady=10)
        tk.Button(self.init_frame, text="Stop", command=self.stop_collection,
                  font=("Segoe UI", 12), bg="#d9534f", fg="white", padx=10, pady=5)\
            .grid(row=3, column=1, padx=10, pady=10)

    def _setup_results_tab(self):
        self.prediction_output = tk.Label(
            self.result_frame, text="", font=("Segoe UI", 12), bg="#f4f4f4", anchor="w", justify="left"
        )
        self.prediction_output.pack(pady=10, fill="x")

        ttk.Button(self.result_frame, text="Predict NPK", command=self.predict_npk).pack(pady=6)
        ttk.Button(self.result_frame, text="Download CSV", command=self.download_csv).pack(pady=6)
        ttk.Button(self.result_frame, text="Delete Sample", command=self.delete_sample).pack(pady=6)

    def start_collection(self):
        name = self.name_entry.get().strip()
        try:
            size = int(self.size_entry.get())
        except Exception:
            messagebox.showerror("Error", "Invalid sample size")
            return
        if not name:
            messagebox.showerror("Error", "Enter a sample name")
            return

        threading.Thread(
            target=self._run_collection_with_progress,
            args=(name, size),
            daemon=True
        ).start()

    def _run_collection_with_progress(self, name, size):
        self.backend.set({'Sample_Name': name, 'Sample_Size': size, 'Start': True, 'Status': 'Ongoing'})
        while True:
            time.sleep(1)
            status_data = self.fb.user_ref.get()
            if not status_data or status_data.get("Status") != "Ongoing":
                break

            tempdata = self.fb.temp_ref.get()
            count = len(tempdata) if tempdata else 0
            # assuming each row has 6 channels
            progress = min(int((count / max(size * 6, 1)) * 100), 100)

            self.root.after(0, self.progress_var.set, progress)

        tempdata = self.fb.temp_ref.get()
        if tempdata:
            self.fb.soil_ref.child(name).set(tempdata)
            self.fb.temp_ref.delete()
        self.fb.user_ref.update({"Start": False, "Status": "Done"})
        self.root.after(0, lambda: messagebox.showinfo("Done", f"Sample '{name}' collected."))

    def stop_collection(self):
        self.fb.user_ref.update({"Start": False, "Status": "Done"})
        self.fb.temp_ref.delete()
        messagebox.showinfo("Stopped", "Process stopped and data cleared.")

    def predict_npk(self):
        samples = self.fb.soil_ref.get()
        if not samples:
            messagebox.showinfo("No Samples", "No samples found.")
            return
        sample_name = self._ask_sample_name(samples)
        if sample_name:
            try:
                res = self.backend.NPK_prediction(sample_name)
            except Exception as e:
                messagebox.showerror("Prediction Error", str(e))
                return
            if res:
                msg = f"N: {res['N']}, P: {res['P']}, K: {res['K']}"
                self.prediction_output.config(text=msg)
                messagebox.showinfo("Prediction", msg)
            else:
                messagebox.showwarning("No Data", f"No valid readings for {sample_name}.")

    def download_csv(self):
        samples = self.fb.soil_ref.get()
        if not samples:
            messagebox.showinfo("No Samples", "No samples found.")
            return
        sample_name = self._ask_sample_name(samples)
        if sample_name:
            path = self.backend.download_csv(sample_name)
            if path == 0:
                messagebox.showwarning("No Data", f"No data for {sample_name}.")

    def delete_sample(self):
        samples = self.fb.soil_ref.get()
        if not samples:
            messagebox.showinfo("No Samples", "No samples found.")
            return
        sample_name = self._ask_sample_name(samples)
        if sample_name:
            confirm = messagebox.askyesno("Confirm", f"Delete '{sample_name}'?")
            if confirm:
                self.fb.soil_ref.child(sample_name).delete()
                self.fb.res_ref.child(sample_name).delete()
                messagebox.showinfo("Deleted", f"{sample_name} removed.")

    def _ask_sample_name(self, samples_dict):
        sample_list = "\n".join(sorted(samples_dict.keys()))
        return tk.simpledialog.askstring("Sample Name", f"Available:\n{sample_list}\nEnter name:")

# -------------------------------
# Main
# -------------------------------
def main():
    fb = FirebaseConnect()
    backend = Backend(fb)

    root = tk.Tk()
    app = SoilApp(root, backend, fb)
    root.mainloop()





# # import tkinter as tk
# # from tkinter import messagebox, ttk, filedialog
# # import os
# # import joblib
# # import numpy as np
# # import csv
# # import time
# # from parameters import *
# # import firebase_admin
# # from firebase_admin import credentials, db

# # # Firebase handler
# # class FirebaseConnect:
# #     def __init__(self):
# #         self.cred_path = CRED_PATH
# #         self.db_url = URL
# #         self.initialize()

# #     def initialize(self):
# #         try:
# #             cred = credentials.Certificate(self.cred_path)
# #             firebase_admin.initialize_app(cred, {'databaseURL': self.db_url})
# #             print("✅ Firebase connected")
# #             self.user_ref = db.reference("Initialization")
# #             self.soil_ref = db.reference("Soil_Data")
# #             self.res_ref = db.reference("results")
# #             self.temp_ref = db.reference("tempData")
# #         except Exception as e:
# #             print("❌ Firebase init failed")
# #             print(f"Error: {e}")

# # # Backend with .pkl models
# # class Backend:
# #     def __init__(self, firebase_handler):
# #         self.fb = firebase_handler
# #         try:
# #             self.scaler = joblib.load(os.path.join(MODEL_PATH, "scaler.pkl"))
# #             self.model_N = joblib.load(os.path.join(MODEL_PATH, "ExtraTrees_N_gt.pkl"))
# #             self.model_P = joblib.load(os.path.join(MODEL_PATH, "ExtraTrees_P_gt.pkl"))
# #             self.model_K = joblib.load(os.path.join(MODEL_PATH, "ExtraTrees_K_gt.pkl"))
# #         except Exception as e:
# #             print(f"❌ Error loading model files: {e}")
# #             raise

# #     def set(self, data):
# #         self.fb.user_ref.set(data)

# #     def get(self):
# #         result = self.fb.user_ref.get()
# #         return list(result.values()) if result else (0, 0, 0, 0)

# #     def collect(self, data):
# #         self.set(data)
# #         Sample_Name, Sample_Size, _, Status = self.get()
# #         while Status == "Ongoing":
# #             _, _, _, Status = self.get()
# #             time.sleep(1)

# #         if Status == 'Done':
# #             self.set({'Sample_Name': Sample_Name, 'Sample_Size': Sample_Size, 'Start': False, 'Status': 'Done'})
# #             tempdata = self.fb.temp_ref.get()
# #             self.fb.soil_ref.child(Sample_Name).set(tempdata)
# #             self.fb.temp_ref.delete()

# #     def NPK_prediction(self, Sample_Name):
# #         _, _, _, Status = self.get()
# #         if Status == 'Ongoing':
# #             print("Please wait, gathering samples")
# #             return None
# #         data = self.fb.soil_ref.child(str(Sample_Name)).get()
# #         data = [row for row in data if isinstance(row, list) and len(row) >= 6]
# #         if not data:
# #             return None

# #         input_data = np.mean(np.array(data, dtype=float), axis=0).reshape(1, -1)
# #         input_scaled = self.scaler.transform(input_data)

# #         predictions = {
# #             "N": round(self.model_N.predict(input_scaled)[0], 3),
# #             "P": round(self.model_P.predict(input_scaled)[0], 3),
# #             "K": round(self.model_K.predict(input_scaled)[0], 3)
# #         }

# #         self.fb.res_ref.child(Sample_Name).set(predictions)
# #         return predictions

# #     def download_csv(self, Sample_Name):
# #         data = self.fb.soil_ref.child(Sample_Name).get()
# #         data = [row for row in data if isinstance(row, list) and len(row) >= 6]
# #         if not data:
# #             return 0
# #         file_path = filedialog.asksaveasfilename(initialfile=f"{Sample_Name}.csv", defaultextension=".csv")
# #         if file_path:
# #             with open(file_path, 'w', newline='') as csvfile:
# #                 writer = csv.writer(csvfile)
# #                 writer.writerows(data)
# #             return file_path
# #         return 0

# # # Main GUI class using modern layout
# # class SoilApp:
# #     def __init__(self, root, backend, fb):
# #         self.root = root
# #         self.backend = backend
# #         self.fb = fb
# #         self.root.title("Soil NPK Prediction")
# #         self.root.geometry("520x500")

# #         self.notebook = ttk.Notebook(root)
# #         self.notebook.pack(pady=10, expand=True, fill="both")

# #         self.init_frame = ttk.Frame(self.notebook)
# #         self.result_frame = ttk.Frame(self.notebook)

# #         self.notebook.add(self.init_frame, text="Initialization")
# #         self.notebook.add(self.result_frame, text="Results")

# #         self.setup_initialization_tab()
# #         self.setup_results_tab()

# #     def setup_initialization_tab(self):
# #         ttk.Label(self.init_frame, text="Sample Name:").grid(row=0, column=0, padx=10, pady=10)
# #         self.name_entry = ttk.Entry(self.init_frame)
# #         self.name_entry.grid(row=0, column=1)

# #         ttk.Label(self.init_frame, text="Sample Size:").grid(row=1, column=0, padx=10, pady=10)
# #         self.size_entry = ttk.Entry(self.init_frame)
# #         self.size_entry.grid(row=1, column=1)

       
# #         self.progress_var = tk.IntVar()
# #         self.progress_bar = ttk.Progressbar(self.init_frame, orient="horizontal", length=300, mode="determinate", variable=self.progress_var)
# #         self.progress_bar.grid(row=2, column=1, padx=20, pady=20)

# #         # tk.Button(self.init_frame, text="Start", command=self.process_handler.start_process, font=("Arial", 14), bg="green", fg="white").grid(row=3, column=0, padx=20, pady=20)
# #         # tk.Button(self.init_frame, text="Stop", command=self.process_handler.stop_process, font=("Arial", 14), bg="red", fg="white").grid(row=3, column=1, padx=20, pady=20)
# #         tk.Button(
# #             self.init_frame,
# #             text="Start",
# #             command=self.process_handler.start_process,
# #             font=("Segoe UI", 12),
# #             bg="#007acc",
# #             fg="white",
# #             activebackground="#005a9e",
# #             activeforeground="white",
# #             relief="flat",
# #             padx=10,
# #             pady=5
# #         ).grid(row=3, column=0, padx=20, pady=20)
# #         tk.Button(
# #             self.init_frame,
# #             text="Stop",
# #             command=self.process_handler.stop_process,
# #             font=("Segoe UI", 12),
# #             bg="#d9534f",
# #             fg="white",
# #             activebackground="#c9302c",
# #             activeforeground="white",
# #             relief="flat",
# #             padx=10,
# #             pady=5
# #         ).grid(row=3, column=1, padx=20, pady=20)



# #     def setup_results_tab(self):
# #         self.prediction_output = tk.Label(self.result_frame, text="", font=("Segoe UI", 12), bg="#f4f4f4", anchor="w", justify="left")
# #         self.prediction_output.pack(pady=10, fill="x")

# #         ttk.Button(self.result_frame, text="Download CSV", command=self.download_csv).pack(pady=5)
# #         ttk.Button(self.result_frame, text="Predict NPK", command=self.predict_npk).pack(pady=5)
# #         ttk.Button(self.result_frame, text="Delete Sample", command=self.delete_sample).pack(pady=5)

# #     def start_collection(self):
# #         name = self.name_entry.get()
# #         try:
# #             size = int(self.size_entry.get())
# #         except:
# #             messagebox.showerror("Error", "Invalid sample size")
# #             return

# #         self.backend.collect({'Sample_Name': name, 'Sample_Size': size, 'Start': True, 'Status': 'Ongoing'})

# #     def stop_collection(self):
# #         self.fb.user_ref.update({"Start": False, "Status": "Done"})
# #         self.fb.temp_ref.delete()
# #         messagebox.showinfo("Stopped", "Process stopped and data cleared.")

# #     def predict_npk(self):
# #         samples = self.fb.soil_ref.get()
# #         if not samples:
# #             messagebox.showinfo("No Samples", "No samples found.")
# #             return
# #         sample_name = self.ask_sample_name(samples)
# #         if sample_name:
# #             res = self.backend.NPK_prediction(sample_name)
# #             if res:
# #                 msg = f"N: {res['N']}, P: {res['P']}, K: {res['K']}"
# #                 self.prediction_output.config(text=msg)
# #                 messagebox.showinfo("Prediction", msg)

# #     def download_csv(self):
# #         samples = self.fb.soil_ref.get()
# #         if not samples:
# #             messagebox.showinfo("No Samples", "No samples found.")
# #             return
# #         sample_name = self.ask_sample_name(samples)
# #         if sample_name:
# #             path = self.backend.download_csv(sample_name)
# #             if path == 0:
# #                 messagebox.showwarning("No Data", f"No data for {sample_name}.")

# #     def delete_sample(self):
# #         samples = self.fb.soil_ref.get()
# #         if not samples:
# #             messagebox.showinfo("No Samples", "No samples found.")
# #             return
# #         sample_name = self.ask_sample_name(samples)
# #         if sample_name:
# #             confirm = messagebox.askyesno("Confirm", f"Delete '{sample_name}'?")
# #             if confirm:
# #                 self.fb.soil_ref.child(sample_name).delete()
# #                 self.fb.res_ref.child(sample_name).delete()
# #                 messagebox.showinfo("Deleted", f"{sample_name} removed.")

# #     def ask_sample_name(self, samples_dict):
# #         sample_list = "\n".join(samples_dict.keys())
# #         return tk.simpledialog.askstring("Sample Name", f"Available:\n{sample_list}\nEnter name:")

# # def main():
# #     fb = FirebaseConnect()
# #     backend = Backend(fb)

# #     root = tk.Tk()
# #     app = SoilApp(root, backend, fb)
# #     root.mainloop()
# import tkinter as tk
# from tkinter import messagebox, ttk, filedialog
# import os
# import joblib
# import numpy as np
# import csv
# import time
# from parameters import *
# import firebase_admin
# from firebase_admin import credentials, db
# import threading

# # Firebase handler
# class FirebaseConnect:
#     def __init__(self):
#         self.cred_path = CRED_PATH
#         self.db_url = URL
#         self.initialize()

#     def initialize(self):
#         try:
#             cred = credentials.Certificate(self.cred_path)
#             firebase_admin.initialize_app(cred, {'databaseURL': self.db_url})
#             print("✅ Firebase connected")
#             self.user_ref = db.reference("Initialization")
#             self.soil_ref = db.reference("Soil_Data")
#             self.res_ref = db.reference("results")
#             self.temp_ref = db.reference("tempData")
#         except Exception as e:
#             print("❌ Firebase init failed")
#             print(f"Error: {e}")

# # Backend with .pkl models
# class Backend:
#     def __init__(self, firebase_handler):
#         self.fb = firebase_handler
#         try:
#             self.scaler = joblib.load(os.path.join(MODEL_PATH, "scaler.pkl"))
#             self.model_N = joblib.load(os.path.join(MODEL_PATH, "ExtraTrees_N_gt.pkl"))
#             self.model_P = joblib.load(os.path.join(MODEL_PATH, "ExtraTrees_P_gt.pkl"))
#             self.model_K = joblib.load(os.path.join(MODEL_PATH, "ExtraTrees_K_gt.pkl"))
#         except Exception as e:
#             print(f"❌ Error loading model files: {e}")
#             raise

#     def set(self, data):
#         self.fb.user_ref.set(data)

#     def get(self):
#         result = self.fb.user_ref.get()
#         return list(result.values()) if result else (0, 0, 0, 0)

#     def collect(self, data):
#         self.set(data)
#         Sample_Name, Sample_Size, _, Status = self.get()
#         while Status == "Ongoing":
#             _, _, _, Status = self.get()
#             time.sleep(1)

#         if Status == 'Done':
#             self.set({'Sample_Name': Sample_Name, 'Sample_Size': Sample_Size, 'Start': False, 'Status': 'Done'})
#             tempdata = self.fb.temp_ref.get()
#             self.fb.soil_ref.child(Sample_Name).set(tempdata)
#             self.fb.temp_ref.delete()

#     def NPK_prediction(self, Sample_Name):
#         _, _, _, Status = self.get()
#         if Status == 'Ongoing':
#             print("Please wait, gathering samples")
#             return None
#         data = self.fb.soil_ref.child(str(Sample_Name)).get()
#         data = [row for row in data if isinstance(row, list) and len(row) >= 6]
#         if not data:
#             return None

#         input_data = np.mean(np.array(data, dtype=float), axis=0).reshape(1, -1)
#         input_scaled = self.scaler.transform(input_data)

#         predictions = {
#             "N": round(self.model_N.predict(input_scaled)[0], 3),
#             "P": round(self.model_P.predict(input_scaled)[0], 3),
#             "K": round(self.model_K.predict(input_scaled)[0], 3)
#         }

#         self.fb.res_ref.child(Sample_Name).set(predictions)
#         return predictions

#     def download_csv(self, Sample_Name):
#         data = self.fb.soil_ref.child(Sample_Name).get()
#         data = [row for row in data if isinstance(row, list) and len(row) >= 6]
#         if not data:
#             return 0
#         file_path = filedialog.asksaveasfilename(initialfile=f"{Sample_Name}.csv", defaultextension=".csv")
#         if file_path:
#             with open(file_path, 'w', newline='') as csvfile:
#                 writer = csv.writer(csvfile)
#                 writer.writerows(data)
#             return file_path
#         return 0

# # Main GUI class using frontend structure
# class SoilApp:
#     def __init__(self, root, backend, fb):
#         self.root = root
#         self.backend = backend
#         self.fb = fb
#         self.root.title("Soil NPK Prediction")
#         self.root.geometry("520x500")

#         self.notebook = ttk.Notebook(root)
#         self.notebook.pack(pady=10, expand=True, fill="both")

#         self.init_frame = ttk.Frame(self.notebook)
#         self.result_frame = ttk.Frame(self.notebook)

#         self.notebook.add(self.init_frame, text="Initialization")
#         self.notebook.add(self.result_frame, text="Results")

#         self.setup_initialization_tab()
#         self.setup_results_tab()

#     def setup_initialization_tab(self):
#         ttk.Label(self.init_frame, text="Sample Name:").grid(row=0, column=0, padx=10, pady=10)
#         self.name_entry = ttk.Entry(self.init_frame)
#         self.name_entry.grid(row=0, column=1)

#         ttk.Label(self.init_frame, text="Sample Size:").grid(row=1, column=0, padx=10, pady=10)
#         self.size_entry = ttk.Entry(self.init_frame)
#         self.size_entry.grid(row=1, column=1)

#         self.progress_var = tk.IntVar()
#         self.progress_bar = ttk.Progressbar(self.init_frame, orient="horizontal", length=300, mode="determinate", variable=self.progress_var)
#         self.progress_bar.grid(row=2, column=1, padx=20, pady=20)

#         tk.Button(self.init_frame, text="Start", command=self.start_collection, font=("Segoe UI", 12), bg="#007acc", fg="white", padx=10, pady=5).grid(row=3, column=0, padx=10, pady=10)
#         tk.Button(self.init_frame, text="Stop", command=self.stop_collection, font=("Segoe UI", 12), bg="#d9534f", fg="white", padx=10, pady=5).grid(row=3, column=1, padx=10, pady=10)

#     def setup_results_tab(self):
#         self.prediction_output = tk.Label(self.result_frame, text="", font=("Segoe UI", 12), bg="#f4f4f4", anchor="w", justify="left")
#         self.prediction_output.pack(pady=10, fill="x")

#         ttk.Button(self.result_frame, text="Download CSV", command=self.download_csv).pack(pady=5)
#         ttk.Button(self.result_frame, text="Predict NPK", command=self.predict_npk).pack(pady=5)
#         ttk.Button(self.result_frame, text="Delete Sample", command=self.delete_sample).pack(pady=5)

#     # def start_collection(self):
#     #     name = self.name_entry.get()
#     #     try:
#     #         size = int(self.size_entry.get())
#     #     except:
#     #         messagebox.showerror("Error", "Invalid sample size")
#     #         return

#     #     # self.backend.collect({'Sample_Name': name, 'Sample_Size': size, 'Start': True, 'Status': 'Ongoing'})
        

#     #     threading.Thread(
#     #         target=self.backend.collect,
#     #         args=({'Sample_Name': name, 'Sample_Size': size, 'Start': True, 'Status': 'Ongoing'},),
#     #         daemon=True
#     #     ).start()

#     def start_collection(self):
#         name = self.name_entry.get()
#         try:
#             size = int(self.size_entry.get())
#         except:
#             messagebox.showerror("Error", "Invalid sample size")
#             return

#         # Start in background thread
#         threading.Thread(
#             target=self.run_collection_with_progress,
#             args=(name, size),
#             daemon=True
#         ).start()
#     def run_collection_with_progress(self, name, size):
#         self.backend.set({'Sample_Name': name, 'Sample_Size': size, 'Start': True, 'Status': 'Ongoing'})
        
#         while True:
#             time.sleep(1)  # polling interval
#             status_data = self.fb.user_ref.get()
#             if not status_data or status_data.get("Status") != "Ongoing":
#                 break

#             tempdata = self.fb.temp_ref.get()
#             count = len(tempdata) if tempdata else 0
#             progress = (count / (size * 6)) * 100

#             self.root.after(0, self.progress_var.set, progress)
#             print(f"Status: {status_data.get('Status')}, Count: {count}, Progress: {progress}")


#         # Final save if done
#         tempdata = self.fb.temp_ref.get()
#         if tempdata:
#             self.fb.soil_ref.child(name).set(tempdata)
#             self.fb.temp_ref.delete()
#             self.fb.user_ref.update({"Start": False, "Status": "Done"})
#             self.root.after(0, lambda: messagebox.showinfo("Done", f"Sample '{name}' collected."))

#     def stop_collection(self):
#         self.fb.user_ref.update({"Start": False, "Status": "Done"})
#         self.fb.temp_ref.delete()
#         messagebox.showinfo("Stopped", "Process stopped and data cleared.")

#     def predict_npk(self):
#         samples = self.fb.soil_ref.get()
#         if not samples:
#             messagebox.showinfo("No Samples", "No samples found.")
#             return
#         sample_name = self.ask_sample_name(samples)
#         if sample_name:
#             res = self.backend.NPK_prediction(sample_name)
#             if res:
#                 msg = f"N: {res['N']}, P: {res['P']}, K: {res['K']}"
#                 self.prediction_output.config(text=msg)
#                 messagebox.showinfo("Prediction", msg)

#     def download_csv(self):
#         samples = self.fb.soil_ref.get()
#         if not samples:
#             messagebox.showinfo("No Samples", "No samples found.")
#             return
#         sample_name = self.ask_sample_name(samples)
#         if sample_name:
#             path = self.backend.download_csv(sample_name)
#             if path == 0:
#                 messagebox.showwarning("No Data", f"No data for {sample_name}.")

#     def delete_sample(self):
#         samples = self.fb.soil_ref.get()
#         if not samples:
#             messagebox.showinfo("No Samples", "No samples found.")
#             return
#         sample_name = self.ask_sample_name(samples)
#         if sample_name:
#             confirm = messagebox.askyesno("Confirm", f"Delete '{sample_name}'?")
#             if confirm:
#                 self.fb.soil_ref.child(sample_name).delete()
#                 self.fb.res_ref.child(sample_name).delete()
#                 messagebox.showinfo("Deleted", f"{sample_name} removed.")

#     def ask_sample_name(self, samples_dict):
#         sample_list = "\n".join(samples_dict.keys())
#         return tk.simpledialog.askstring("Sample Name", f"Available:\n{sample_list}\nEnter name:")

# def main():
#     fb = FirebaseConnect()
#     backend = Backend(fb)

#     root = tk.Tk()
#     app = SoilApp(root, backend, fb)
#     root.mainloop()

if __name__ == '__main__':
    main()
