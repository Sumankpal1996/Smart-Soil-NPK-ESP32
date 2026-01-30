import firebase_admin
from firebase_admin import credentials, db
from app.parameters import FIREBASE_CRED, FIREBASE_DB_URL

class FirebaseConnect:
    def __init__(self):
        if not firebase_admin._apps:
            cred = credentials.Certificate(FIREBASE_CRED)
            firebase_admin.initialize_app(cred, {"databaseURL": FIREBASE_DB_URL})

        self.user_ref = db.reference("Initialization")
        self.soil_ref = db.reference("Soil_Data")
        self.res_ref  = db.reference("results")
        self.temp_ref = db.reference("tempData")
