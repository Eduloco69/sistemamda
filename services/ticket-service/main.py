from app.utils.logger import setup_logging
setup_logging()

from flask import Flask
from app.routes.ticket_routes import ticket_bp
from app.routes.empresa_routes import empresa_bp
from app.routes.sucursal_routes import sucursal_bp
from app.routes.categorias_routes import categoria_bp
from app.routes.departamento_routes import departamento_bp

app = Flask(__name__)

app.register_blueprint(ticket_bp, url_prefix="/ticket")
app.register_blueprint(sucursal_bp, url_prefix="/sucursal")
app.register_blueprint(empresa_bp, url_prefix="/empresa")
app.register_blueprint(categoria_bp, url_prefix="/categoria")
app.register_blueprint(departamento_bp, url_prefix="/departamento")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)