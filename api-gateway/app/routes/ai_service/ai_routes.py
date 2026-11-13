import os
from flask import Blueprint
from app.services.proxy_service import proxy_request

ia_bp = Blueprint("ia", __name__)

AI_SERVICE = os.getenv("AI_SERVICE")

@ia_bp.route("/clasificar", methods=['POST'])
def clasificar():
    return proxy_request(f"{AI_SERVICE}/clasificar")

@ia_bp.route("/health", methods=['GET'])
def health():
    return proxy_request(f"{AI_SERVICE}/health") 