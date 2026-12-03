from flask import request, jsonify, make_response
from app.services.auth_service import *
from app.services.acceso_service import acceso_pagina_service, menu_service

def register():
    data = request.json
    r, s = register_user(data)
    return jsonify(r), s

def login():
    data = request.json
    r, s = login_user(data)

    if "Error" in r:
        return jsonify(r), s

    token = r["token"]

    response = make_response({"message": "Login exitoso"})

    response.set_cookie(
        "access_token",
        token,
        httponly=True,
        secure=False,
        samesite="Lax",
        max_age=60*60*12
    )

    return response

def logout():
    response = make_response({"message": "Logout exitoso"})
    response.delete_cookie("access_token")
    return response

def verify_controller():
    # Solo datos de sesión: los permisos los evalúa el backend (/auth/acceso, /auth/menu)
    # (sin userId: el frontend no lo necesita; "mine" en el chat lo calcula message-service)
    return jsonify({"email": request.user.get("email")}), 200

def acceso_pagina_controller(pagina):
    r, s = acceso_pagina_service(pagina, request.user["userId"])
    return jsonify(r), s

def menu_controller():
    r, s = menu_service(request.user["userId"])
    return jsonify(r), s

def get_perfil():
    user_id = request.user["userId"]
    r, s = perfil_user(user_id)

    return jsonify(r), s

def validar_token_controller():
    token = request.args.get('token')
    r, s = val_change_pass_service(token)

    return jsonify(r), s

def cambiar_contraseña_controller():
    token = request.args.get('token')
    data = request.json
    if not token:
        return jsonify({
            'Mensaje':'Token obligatorio'
        }), 422
    
    r, s = cambiar_contraseña_service(token, data)

    return jsonify(r), s

def recuperar_contraseña_controller():
    mail = request.args.get('mail')
    r, s = recuperar_contraseña_service(mail)

    return jsonify(r), s

def buscar_usuario_controller():
    user_data = request.user
    permisos = user_data.get('permisos', [])

    rut = request.args.get('rut')
    mail = request.args.get('mail')
    r, s = buscar_usuario_service(rut, mail, permisos)
    return jsonify(r), s

def modificar_usuario_controller(user_id):
    data = request.json
    user_data = request.user
    permisos = user_data.get('permisos', [])

    r,s = modificar_usuario_service(user_id, data, permisos)
    return jsonify(r), s

def obtener_roles_controller():
    r, s = obtener_roles_service()
    return jsonify(r), s

def exportar_usuarios_controller():
    user_data = request.user
    user_id = user_data.get('userId')
    permisos = user_data.get('permisos', [])
    r, s = exportar_usuarios_service(permisos, actor_id=user_id)

    return r, s

def exportar_logs_controller():
    user_data = request.user
    user_id = user_data.get('userId')
    permisos = user_data.get('permisos', [])
    r, s = exportar_logs_service(filtros=request.args.to_dict(), permisos=permisos, actor_id=user_id)

    return r, s

def exportar_logins_controller():
    user_data = request.user
    user_id = user_data.get('userId')
    permisos = user_data.get('permisos', [])
    r, s = exportar_logins_service(filtros=request.args.to_dict(), permisos=permisos, actor_id=user_id)

    return r, s