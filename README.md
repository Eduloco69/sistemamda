# Mesa de Ayuda

Sistema de tickets: frontend React + API Gateway Flask + microservicios Flask (auth, ticket, message,
notification, ai), todo en Docker.

## Proyecto desarrollado por

Eduardo Bravo Diaz

## Requisitos

- **Docker Desktop** (con Docker Compose v2).
- **SQL Server** 2019 o superior, accesible desde Docker (por defecto, en el mismo PC).
  El driver ODBC 18 ya viene instalado en las imágenes: no hay que instalar nada en Windows.
- **Servidor FTP** para los adjuntos (por ejemplo, el FTP de IIS) con la carpeta indicada en `FTP_FOLDER`.
- **Cuenta SMTP** para los correos (registro, recuperación de clave, cambios de estado).

No hace falta instalar Python ni Node en el equipo: las dependencias viven dentro de los contenedores.

## 1. Base de datos

Ejecutar los scripts de `bd/` en SQL Server, en este orden:

| # | Script | Qué hace |
|---|---|---|
| 1 | `MDA_tables.sql` | Crea la BD `MesaDeAyuda` y sus tablas |
| 2 | `comunas.sql` | Regiones, provincias y comunas |
| 3 | `Seed.sql` | Datos base: estados, prioridades, permisos, roles, categorías... |
| 4 | `Views.sql` | Vistas (`v_lista_tickets`, `v_detalle_tickets`, ...) |
| 5 | `Triggers.sql` | Triggers |
| — | `TicketEjemplos.sql`, `TicketsEjemplos2.sql` | Opcional: tickets de prueba |
| — | `EliminarDatos.sql` | **Borra** los datos (solo para reiniciar un ambiente de pruebas) |

SQL Server debe aceptar conexiones TCP en el puerto configurado (por defecto 1433) y autenticación SQL.

## 2. Variables de entorno

Hay dos archivos `.env` (no se suben al repositorio):

```powershell
Copy-Item .env.example .env
Copy-Item frontend\.env.example frontend\.env
```

**`.env` (raíz)**, lo leen todos los servicios:

| Variable | Valor |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Conexión a SQL Server. Si SQL Server corre en el mismo PC usa `DB_HOST=host.docker.internal` (no depende de la IP de tu red) |
| `DB_DRIVER` | Opcional. Por defecto `ODBC Driver 18 for SQL Server` |
| `FTP_HOST`, `FTP_PORT`, `FTP_USER`, `FTP_PASSWORD`, `FTP_FOLDER` | Servidor FTP de adjuntos. En el mismo PC: `FTP_HOST=host.docker.internal` |
| `SMTP_*` | Servidor de correo |
| `FRONTEND_URL` | `http://localhost:5001` (origen permitido por CORS) |
| `JWT_SECRET`, `INTERNAL_API_KEY`, `GATEWAY_API_KEY`, `AI_API_KEY`, `CRON_KEY` | Claves largas y aleatorias (ver abajo) |
| `AUTH_SERVICE`, `TICKET_SERVICE`, ... | URLs internas de Docker; no cambiarlas |
| `IA_HABILITADA`, `COMPOSE_PROFILES` | IA opcional, ver [Inteligencia artificial (opcional)](#inteligencia-artificial-opcional) |

**`frontend/.env`**:

| Variable | Valor |
|---|---|
| `VITE_API_URL` | `http://localhost:5011` (el gateway) |
| `VITE_API_KEY` | El **mismo** valor que `GATEWAY_API_KEY` |

Para generar cada clave (ejecutar una vez por clave):

```powershell
[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(48))
```

## 3. Ejecutar en desarrollo

```powershell
docker compose -f docker-compose.dev.yml up --build -d
```

| Qué | URL |
|---|---|
| Frontend | http://localhost:5001 |
| API Gateway | http://localhost:5011 |
| Documentación de endpoints (Swagger UI) | http://localhost:5012 |

En desarrollo el código está montado como volumen y Flask/Vite recargan solos al guardar.
Los microservicios no publican puertos: solo se accede a ellos a través del gateway.

Comandos útiles:

```powershell
docker compose -f docker-compose.dev.yml ps
```

```powershell
docker compose -f docker-compose.dev.yml logs -f ticket-service
```

```powershell
docker compose -f docker-compose.dev.yml down
```

Si cambias el `.env`, recrea los contenedores (un `restart` no vuelve a leerlo):

```powershell
docker compose -f docker-compose.dev.yml up -d --force-recreate
```

> Tip: si defines la variable de entorno de usuario `COMPOSE_FILE=docker-compose.dev.yml`, puedes omitir
> el `-f docker-compose.dev.yml` en todos los comandos.

## 4. Ejecutar en producción

```powershell
docker compose -f docker-compose.prod.yml up --build -d
```

En producción los servicios corren con gunicorn, sin volúmenes de código, y el frontend se sirve compilado.
El gateway (5011) y el frontend (5001) solo escuchan en `127.0.0.1`: se publican con un proxy inverso (IIS, nginx...).

## Inteligencia artificial (opcional)

El clasificador (`ai-service`) es opcional. El resto del sistema (login, usuarios, tickets, mensajes,
notificaciones) no depende de él y la creación manual de tickets funciona igual.

| Modalidad | `.env` | Efecto |
|---|---|---|
| **Sin IA** (por defecto) | `IA_HABILITADA=false` y sin `COMPOSE_PROFILES` | `ai-service` no se construye ni se levanta; `/ia/*` responde `503` "El servicio de IA se encuentra deshabilitado temporalmente" |
| **Con IA** | `IA_HABILITADA=true` y `COMPOSE_PROFILES=ia` | Se construye y levanta `ai-service`; el gateway reenvía `/ia/*` |

El asistente (`/asistente`) solo lo ven los roles con el permiso `VER_CHATBOT`. Si la IA está deshabilitada y
alguien lo usa, pide elegir la categoría manualmente.

Para habilitar la IA (el build descarga el modelo desde Hugging Face, así que necesita salida HTTPS):

1. En `.env`: `IA_HABILITADA=true` y `COMPOSE_PROFILES=ia` (y `AI_API_KEY` con una clave larga).
2. `docker compose -f docker-compose.prod.yml up --build -d --force-recreate`
3. Asignar `VER_CHATBOT` a los roles que deban usar el asistente (cerrar sesión y volver a entrar).

## 5. Primer uso

Los usuarios no vienen en `Seed.sql`. El primero se crea con `POST /auth/register`: la clave temporal llega
por correo y se pide cambiarla al primer login. El rol se asigna en el registro (`1` Administrador,
`2` Supervisor, `3` Técnico, `4` Usuario).

Los permisos van dentro del token de sesión: si cambias los permisos de un rol, el usuario debe cerrar
sesión y volver a entrar.

## Documentación de endpoints

Todos los endpoints del gateway están descritos en [`docs/openapi.yaml`](docs/openapi.yaml) (OpenAPI 3):

- **Ver**: con el stack levantado, abrir http://localhost:5012 (Swagger UI).
- **Probar**: importar `docs/openapi.yaml` en Postman (*Import → File*). Toda petición necesita el header
  `X-API-Key` y, salvo las públicas, la cookie `access_token` que entrega `POST /auth/login`.

Al crear o cambiar un endpoint, actualiza también `docs/openapi.yaml`.

## Logs

- Archivos: `logs/<servicio>/app-AAAA-MM-DD.log` (uno por día).
- Auditoría en BD: tabla `logSistema`.
- Limpiar logs antiguos: `bat\limpiar_logs.bat [DIAS] [CARPETA] [/SIMULAR]` (por defecto 30 días).
