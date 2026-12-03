import datetime
import os

import jwt

JWT_SECRET = os.getenv("JWT_SECRET", "secret123")


def generate_token(user):
    payload = {
        "userId": user["userId"],
        "email": user["userMail"],
        "permisos": user["permisos"],
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=8)
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")
