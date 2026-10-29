/*
CREATE DATABASE MesaDeAyuda;
GO
USE MesaDeAyuda;
GO
*/

CREATE TABLE [regiones] (
  [regionId]    INT PRIMARY KEY,
  [region]      VARCHAR(64) NOT NULL,
  [abreviatura] VARCHAR(4)  NOT NULL,
  [capital]     VARCHAR(64) NOT NULL
)
GO

CREATE TABLE [provincias] (
  [provinciaId] INT PRIMARY KEY,
  [provincia]   VARCHAR(64) NOT NULL,
  [regionId]    INT NOT NULL
)
GO

CREATE TABLE [comunas] (
  [comunaId]    INT PRIMARY KEY,
  [comuna]      VARCHAR(64) NOT NULL,
  [provinciaId] INT NOT NULL
)
GO

CREATE TABLE [modalidad] (
  [modalidadId] INT PRIMARY KEY,
  [modalidad]   VARCHAR(64) NOT NULL
)
GO

CREATE TABLE [rol] (
  [rolId]    INT PRIMARY KEY,
  [rolGlosa] VARCHAR(20) NOT NULL
)
GO

CREATE TABLE [permisos] (
  [permisoId]   INT PRIMARY KEY,
  [nomPermiso]  VARCHAR(50) NOT NULL UNIQUE,
  [descripcion] VARCHAR(100)
)
GO

CREATE TABLE [rolPermiso] (
  [id]        INT PRIMARY KEY IDENTITY(1,1),
  [rolId]     INT NOT NULL,
  [permisoId] INT NOT NULL,
  CONSTRAINT [UQ_rolPermiso] UNIQUE ([rolId], [permisoId])
)
GO

CREATE TABLE [departamento] (
  [departamentoId]   INT PRIMARY KEY IDENTITY(1,1),
  [nombre]           VARCHAR(50),
  [tipoDepartamento] VARCHAR(20),
  [activo]           BIT NOT NULL DEFAULT (1)
)
GO

CREATE TABLE [sucursal] (
  [sucursalId] INT PRIMARY KEY IDENTITY(1,1),
  [sucursal]   VARCHAR(50),
  [direccion]  VARCHAR(255),
  [comuna]     INT,
  [activo]     BIT NOT NULL DEFAULT (1)
)
GO

CREATE TABLE [departamentoSucursal] (
  [DeptoSucurId]   INT PRIMARY KEY IDENTITY(1,1),
  [departamentoId] INT NOT NULL,
  [sucursalId]     INT NOT NULL,
  CONSTRAINT [UQ_departamentoSucursal] UNIQUE ([departamentoId], [sucursalId])
)
GO

CREATE TABLE [empresas] (
  [empresaId]  INT PRIMARY KEY IDENTITY(1,1),
  [nomEmpresa] NVARCHAR(255),
  [color]      VARCHAR(7),
  [activo]     BIT NOT NULL DEFAULT (1)
)
GO

CREATE TABLE [usuario] (
  [userId]           INT IDENTITY(1,1) PRIMARY KEY,
  [userRut]          VARCHAR(10) UNIQUE NOT NULL,
  [userNom]          VARCHAR(30),
  [userApPat]        VARCHAR(30),
  [userApMat]        VARCHAR(30),
  [userMail]         VARCHAR(100) UNIQUE NOT NULL,
  [userTelMovil]     VARCHAR(15),
  [userTelFijo]      VARCHAR(15),
  [modalidad]        INT,
  [direccion]        VARCHAR(255),
  [comuna]           INT,
  [departamentoId]   INT,
  [password]         VARCHAR(255) NOT NULL,
  [rolId]            INT NOT NULL,
  [fechaCreacion]    DATETIME NOT NULL DEFAULT (GETDATE()),
  [fechaTerminoVig]  DATETIME,
  [ActiveFlg]        BIT NOT NULL DEFAULT (1),
  [changePassFlg]    BIT NOT NULL DEFAULT (1),
  [intentosFallidos] INT NOT NULL DEFAULT (0),
  [bloqueadoHasta]   DATETIME NULL
)
GO

CREATE TABLE [TokenChangePass] (
  [tokenId]         INT PRIMARY KEY IDENTITY(1,1),
  [usuarioId]       INT NOT NULL,
  [tokenHash]       VARCHAR(64) NOT NULL,
  [fechaCreacion]   DATETIME NOT NULL DEFAULT (GETDATE()),
  [fechaExpiracion] DATETIME NOT NULL,
  [usado]           BIT NOT NULL DEFAULT (0),
  [fechaUso]        DATETIME
)
GO

CREATE TABLE [solicitante] (
  [solicitanteId] INT IDENTITY(1,1) PRIMARY KEY,
  [correo]        VARCHAR(100),
  [nombre]        VARCHAR(100),
  [telefono]      VARCHAR(20),
  [fechaCreacion] DATETIME NOT NULL DEFAULT (GETDATE())
)
GO

CREATE TABLE [prioridadTicket] (
  [idPrioridad]     INT PRIMARY KEY,
  [prioridadTicket] VARCHAR(10)
)
GO

CREATE TABLE [tipoTicket] (
  [tipoTicketId] INT IDENTITY(1,1) PRIMARY KEY,
  [tipoTicket]   VARCHAR(50),
  [color]        VARCHAR(7),
  [activo]       BIT NOT NULL DEFAULT (1),
  [adminflg]     BIT NOT NULL DEFAULT (0)
)
GO

CREATE TABLE [estadoTicket] (
  [estadoTicketId] INT PRIMARY KEY,
  [estadoTicket]   VARCHAR(50)
)
GO

CREATE TABLE [categoria] (
  [categoriaId] INT PRIMARY KEY IDENTITY(1,1),
  [categoria]   VARCHAR(50),
  [color]       VARCHAR(7),
  [activo]      BIT NOT NULL DEFAULT (1),
  [adminflg]    BIT NOT NULL DEFAULT (0)
)
GO

CREATE TABLE [subCategoriaTicket] (
  [subCatId]    INT PRIMARY KEY IDENTITY(1,1),
  [subCat]      VARCHAR(50),
  [categoriaId] INT,
  [activo]      BIT NOT NULL DEFAULT (1),
  [adminflg]    BIT NOT NULL DEFAULT (0)
)
GO

CREATE TABLE [ticket] (
  [ticketId]                 INT IDENTITY(1,1) PRIMARY KEY,
  [NroTicket]                VARCHAR(20),
  [tituloTicket]             VARCHAR(50),
  [ticketDesc]               VARCHAR(1000),
  [estadoTicket]             INT,
  [tipoTicket]               INT,
  [ubicacionTicket]          INT,
  [direccion]                VARCHAR(255),
  [comuna]                   INT,
  [prioridadTicket]          INT,
  [subcategoriaTicket]       INT,
  [usuarioSolicitudTicket]   INT,
  [solicitanteTicket]        INT,
  [usuarioTicketCreacion]    INT,
  [usuarioTicketAsignado]    INT,
  [fechaCreacionTicket]      DATETIME NOT NULL DEFAULT (GETDATE()),
  [fechaActualizacionTicket] DATETIME NULL,
  CONSTRAINT [CK_ticket_solicitante]
    CHECK ([usuarioSolicitudTicket] IS NOT NULL OR [solicitanteTicket] IS NOT NULL)
)
GO

CREATE TABLE [derivacionTicket] (
  [derivacionId]         INT PRIMARY KEY IDENTITY(1,1),
  [ticketId]             INT NOT NULL,
  [empresaId]            INT NOT NULL,
  [nroTicket]            VARCHAR(30),
  [fechaDerivacion]      DATETIME NOT NULL DEFAULT (GETDATE()),
  [comentario]           VARCHAR(300),
  [fechaFinalizacion]    DATETIME,
  [derivacionFinalizada] BIT NOT NULL DEFAULT (0),
  [activo]               BIT NOT NULL DEFAULT (1)
)
GO

CREATE TABLE [mensajesTicket] (
  [mensajeId]    INT IDENTITY(1,1) PRIMARY KEY,
  [ticketId]     INT NOT NULL,
  [mensaje]      VARCHAR(1000) NOT NULL,
  [fechaMensaje] DATETIME NOT NULL DEFAULT (GETDATE()),
  [userMensaje]  INT NOT NULL
)
GO

CREATE TABLE [adjunto] (
  [adjuntoId]      INT IDENTITY(1,1) PRIMARY KEY,
  [ticketId]       INT NOT NULL,
  [mensajeId]      INT NULL,
  [nomArchivo]     VARCHAR(255),
  [nomOriginal]    VARCHAR(255),
  [tipoArchivo]    VARCHAR(8),
  [fechaArchivo]   DATETIME NOT NULL DEFAULT (GETDATE()),
  [usuarioAdjunto] INT
)
GO

CREATE TABLE [ticketEncuesta] (
  [encuestaId]    INT IDENTITY(1,1) PRIMARY KEY,
  [ticketId]      INT NOT NULL,
  [calificacion]  INT NOT NULL,
  [mensaje]       VARCHAR(300),
  [fechaEncuesta] DATETIME NOT NULL DEFAULT (GETDATE()),
  CONSTRAINT [UQ_ticketEncuesta_ticket] UNIQUE ([ticketId]),
  CONSTRAINT [CK_ticketEncuesta_calif]  CHECK ([calificacion] BETWEEN 1 AND 5)
)
GO

CREATE TABLE [historialTicket] (
  [historialId]    INT IDENTITY(1,1) PRIMARY KEY,
  [ticketId]       INT NOT NULL,
  [derivacionId]   INT NULL,
  [tipoAccion]     VARCHAR(20) NOT NULL,
  [campo]          VARCHAR(50) NULL,
  [valorAnterior]  VARCHAR(255) NULL,
  [valorNuevo]     VARCHAR(255) NULL,
  [usuarioCambio]  INT NULL,
  [fechaCambio]    DATETIME NOT NULL DEFAULT (GETDATE()),
  [visibleUsuario] BIT NOT NULL DEFAULT (1),
  CONSTRAINT [CK_historialTicket_tipo] CHECK ([tipoAccion] IN
    ('CREACION','ASIGNACION','ESTADO','PRIORIDAD','MODIFICACION','DERIVACION'))
)
GO

CREATE TABLE [notificacion] (
  [notificacionId] INT IDENTITY(1,1) PRIMARY KEY,
  [ticketId]       INT,
  [tipo]           VARCHAR(30),
  [titulo]         VARCHAR(100),
  [mensaje]        VARCHAR(255),
  [fechaCreacion]  DATETIME NOT NULL DEFAULT (GETDATE())
)
GO

CREATE TABLE [usuarioNotificacion] (
  [usuarioNotificacionId] INT IDENTITY(1,1) PRIMARY KEY,
  [usuarioId]             INT NOT NULL,
  [notificacionId]        INT NOT NULL,
  [leidoFlg]              BIT NOT NULL DEFAULT (0),
  [fechaLeido]            DATETIME,
  CONSTRAINT [UQ_usuarioNotificacion] UNIQUE ([usuarioId], [notificacionId])
)
GO

CREATE TABLE [logSistema] (
  [logId]           BIGINT IDENTITY(1,1) PRIMARY KEY,
  [fechaLog]        DATETIME NOT NULL DEFAULT (GETDATE()),
  [usuarioId]       INT NULL,
  [modulo]          VARCHAR(30) NOT NULL,
  [accion]          VARCHAR(50) NOT NULL,
  [entidad]         VARCHAR(50) NULL,
  [entidadId]       INT NULL,
  [resultado]       VARCHAR(10) NOT NULL DEFAULT ('OK'),
  [datosAnteriores] NVARCHAR(MAX) NULL,
  [datosNuevos]     NVARCHAR(MAX) NULL,
  [mensajeError]    VARCHAR(500) NULL,
  [metodoHttp]      VARCHAR(10) NULL,
  [endpoint]        VARCHAR(255) NULL,
  [ip]              VARCHAR(45) NULL,
  [userAgent]       VARCHAR(255) NULL,
  CONSTRAINT [CK_logSistema_resultado] CHECK ([resultado] IN ('OK','ERROR','DENEGADO')),
  CONSTRAINT [CK_logSistema_jsonAnt]   CHECK ([datosAnteriores] IS NULL OR ISJSON([datosAnteriores]) = 1),
  CONSTRAINT [CK_logSistema_jsonNue]   CHECK ([datosNuevos]     IS NULL OR ISJSON([datosNuevos])     = 1)
)
GO

CREATE TABLE [intentoLogin] (
  [intentoId]     BIGINT IDENTITY(1,1) PRIMARY KEY,
  [usuarioId]     INT NULL,
  [identificador] VARCHAR(100) NOT NULL,
  [exitoso]       BIT NOT NULL,
  [motivoFallo]   VARCHAR(30) NULL,
  [ip]            VARCHAR(45) NULL,
  [userAgent]     VARCHAR(255) NULL,
  [fechaIntento]  DATETIME NOT NULL DEFAULT (GETDATE()),
  CONSTRAINT [CK_intentoLogin_motivo] CHECK ([motivoFallo] IS NULL OR [motivoFallo] IN
    ('CLAVE_INCORRECTA','USUARIO_INEXISTENTE','USUARIO_INACTIVO','CUENTA_BLOQUEADA')),
  CONSTRAINT [CK_intentoLogin_coherencia] CHECK
    (([exitoso] = 1 AND [motivoFallo] IS NULL) OR ([exitoso] = 0 AND [motivoFallo] IS NOT NULL))
)
GO

CREATE TABLE [historialPassword] (
  [historialPassId] INT IDENTITY(1,1) PRIMARY KEY,
  [usuarioId]       INT NOT NULL,
  [passwordHash]    VARCHAR(255) NOT NULL,
  [motivo]          VARCHAR(20) NOT NULL,
  [usuarioCambio]   INT NULL,
  [fechaCambio]     DATETIME NOT NULL DEFAULT (GETDATE()),
  CONSTRAINT [CK_historialPassword_motivo] CHECK ([motivo] IN
    ('CREACION','CAMBIO_USUARIO','RESET_TOKEN','RESET_ADMIN'))
)
GO

ALTER TABLE [provincias] ADD CONSTRAINT [FK_provincias_regiones] FOREIGN KEY ([regionId]) REFERENCES [regiones] ([regionId])
ALTER TABLE [comunas]    ADD CONSTRAINT [FK_comunas_provincias]  FOREIGN KEY ([provinciaId]) REFERENCES [provincias] ([provinciaId])
ALTER TABLE [sucursal]   ADD CONSTRAINT [FK_sucursal_comunas]    FOREIGN KEY ([comuna]) REFERENCES [comunas] ([comunaId])
GO

ALTER TABLE [rolPermiso]           ADD CONSTRAINT [FK_rolPermiso_rol]       FOREIGN KEY ([rolId]) REFERENCES [rol] ([rolId])
ALTER TABLE [rolPermiso]           ADD CONSTRAINT [FK_rolPermiso_permisos]  FOREIGN KEY ([permisoId]) REFERENCES [permisos] ([permisoId])
ALTER TABLE [departamentoSucursal] ADD CONSTRAINT [FK_deptoSucur_depto]     FOREIGN KEY ([departamentoId]) REFERENCES [departamento] ([departamentoId])
ALTER TABLE [departamentoSucursal] ADD CONSTRAINT [FK_deptoSucur_sucursal]  FOREIGN KEY ([sucursalId]) REFERENCES [sucursal] ([sucursalId])
GO

ALTER TABLE [usuario] ADD CONSTRAINT [FK_usuario_rol]          FOREIGN KEY ([rolId]) REFERENCES [rol] ([rolId])
ALTER TABLE [usuario] ADD CONSTRAINT [FK_usuario_comunas]      FOREIGN KEY ([comuna]) REFERENCES [comunas] ([comunaId])
ALTER TABLE [usuario] ADD CONSTRAINT [FK_usuario_modalidad]    FOREIGN KEY ([modalidad]) REFERENCES [modalidad] ([modalidadId])
ALTER TABLE [usuario] ADD CONSTRAINT [FK_usuario_departamento] FOREIGN KEY ([departamentoId]) REFERENCES [departamento] ([departamentoId])
ALTER TABLE [TokenChangePass] ADD CONSTRAINT [FK_tokenPass_usuario] FOREIGN KEY ([usuarioId]) REFERENCES [usuario] ([userId])
GO

ALTER TABLE [subCategoriaTicket] ADD CONSTRAINT [FK_subCat_categoria] FOREIGN KEY ([categoriaId]) REFERENCES [categoria] ([categoriaId])
GO

ALTER TABLE [ticket] ADD CONSTRAINT [FK_ticket_tipo]        FOREIGN KEY ([tipoTicket])             REFERENCES [tipoTicket] ([tipoTicketId])
ALTER TABLE [ticket] ADD CONSTRAINT [FK_ticket_estado]      FOREIGN KEY ([estadoTicket])           REFERENCES [estadoTicket] ([estadoTicketId])
ALTER TABLE [ticket] ADD CONSTRAINT [FK_ticket_subcat]      FOREIGN KEY ([subcategoriaTicket])     REFERENCES [subCategoriaTicket] ([subCatId])
ALTER TABLE [ticket] ADD CONSTRAINT [FK_ticket_prioridad]   FOREIGN KEY ([prioridadTicket])        REFERENCES [prioridadTicket] ([idPrioridad])
ALTER TABLE [ticket] ADD CONSTRAINT [FK_ticket_creacion]    FOREIGN KEY ([usuarioTicketCreacion])  REFERENCES [usuario] ([userId])
ALTER TABLE [ticket] ADD CONSTRAINT [FK_ticket_asignado]    FOREIGN KEY ([usuarioTicketAsignado])  REFERENCES [usuario] ([userId])
ALTER TABLE [ticket] ADD CONSTRAINT [FK_ticket_solicitudUs] FOREIGN KEY ([usuarioSolicitudTicket]) REFERENCES [usuario] ([userId])
ALTER TABLE [ticket] ADD CONSTRAINT [FK_ticket_solicitante] FOREIGN KEY ([solicitanteTicket])      REFERENCES [solicitante] ([solicitanteId])
ALTER TABLE [ticket] ADD CONSTRAINT [FK_ticket_ubicacion]   FOREIGN KEY ([ubicacionTicket])        REFERENCES [sucursal] ([sucursalId])
ALTER TABLE [ticket] ADD CONSTRAINT [FK_ticket_comuna]      FOREIGN KEY ([comuna])                 REFERENCES [comunas] ([comunaId])
GO

ALTER TABLE [derivacionTicket] ADD CONSTRAINT [FK_derivacion_ticket]  FOREIGN KEY ([ticketId])  REFERENCES [ticket] ([ticketId])
ALTER TABLE [derivacionTicket] ADD CONSTRAINT [FK_derivacion_empresa] FOREIGN KEY ([empresaId]) REFERENCES [empresas] ([empresaId])
ALTER TABLE [mensajesTicket]   ADD CONSTRAINT [FK_mensajes_ticket]    FOREIGN KEY ([ticketId])  REFERENCES [ticket] ([ticketId])
ALTER TABLE [mensajesTicket]   ADD CONSTRAINT [FK_mensajes_usuario]   FOREIGN KEY ([userMensaje]) REFERENCES [usuario] ([userId])
ALTER TABLE [adjunto]          ADD CONSTRAINT [FK_adjunto_ticket]     FOREIGN KEY ([ticketId])  REFERENCES [ticket] ([ticketId])
ALTER TABLE [adjunto]          ADD CONSTRAINT [FK_adjunto_mensaje]    FOREIGN KEY ([mensajeId]) REFERENCES [mensajesTicket] ([mensajeId])
ALTER TABLE [adjunto]          ADD CONSTRAINT [FK_adjunto_usuario]    FOREIGN KEY ([usuarioAdjunto]) REFERENCES [usuario] ([userId])
ALTER TABLE [ticketEncuesta]   ADD CONSTRAINT [FK_encuesta_ticket]    FOREIGN KEY ([ticketId])  REFERENCES [ticket] ([ticketId])
GO

ALTER TABLE [historialTicket] ADD CONSTRAINT [FK_historial_ticket]     FOREIGN KEY ([ticketId])      REFERENCES [ticket] ([ticketId])
ALTER TABLE [historialTicket] ADD CONSTRAINT [FK_historial_derivacion] FOREIGN KEY ([derivacionId])  REFERENCES [derivacionTicket] ([derivacionId]) 
ALTER TABLE [historialTicket] ADD CONSTRAINT [FK_historial_usuario]    FOREIGN KEY ([usuarioCambio]) REFERENCES [usuario] ([userId])
ALTER TABLE [notificacion]        ADD CONSTRAINT [FK_notificacion_ticket]  FOREIGN KEY ([ticketId])       REFERENCES [ticket] ([ticketId])
ALTER TABLE [usuarioNotificacion] ADD CONSTRAINT [FK_usuNotif_notif]       FOREIGN KEY ([notificacionId]) REFERENCES [notificacion] ([notificacionId])
ALTER TABLE [usuarioNotificacion] ADD CONSTRAINT [FK_usuNotif_usuario]     FOREIGN KEY ([usuarioId])      REFERENCES [usuario] ([userId])
GO

ALTER TABLE [logSistema]        ADD CONSTRAINT [FK_logSistema_usuario]    FOREIGN KEY ([usuarioId])     REFERENCES [usuario] ([userId])
ALTER TABLE [intentoLogin]      ADD CONSTRAINT [FK_intentoLogin_usuario]  FOREIGN KEY ([usuarioId])     REFERENCES [usuario] ([userId])
ALTER TABLE [historialPassword] ADD CONSTRAINT [FK_histPass_usuario]      FOREIGN KEY ([usuarioId])     REFERENCES [usuario] ([userId])
ALTER TABLE [historialPassword] ADD CONSTRAINT [FK_histPass_cambio]       FOREIGN KEY ([usuarioCambio]) REFERENCES [usuario] ([userId])
GO

CREATE UNIQUE INDEX [UX_ticket_NroTicket]    ON [ticket] ([NroTicket])    WHERE [NroTicket] IS NOT NULL
CREATE UNIQUE INDEX [UX_solicitante_correo]  ON [solicitante] ([correo])  WHERE [correo] IS NOT NULL
GO

CREATE INDEX [IX_ticket_estado_fecha] ON [ticket] ([estadoTicket], [fechaCreacionTicket] DESC)
CREATE INDEX [IX_ticket_asignado]     ON [ticket] ([usuarioTicketAsignado])
CREATE INDEX [IX_ticket_solicitudUs]  ON [ticket] ([usuarioSolicitudTicket])
CREATE INDEX [IX_ticket_creacion]     ON [ticket] ([usuarioTicketCreacion])
CREATE INDEX [IX_ticket_solicitante]  ON [ticket] ([solicitanteTicket])

CREATE INDEX [IX_mensajes_ticket_fecha]   ON [mensajesTicket]   ([ticketId], [fechaMensaje])
CREATE INDEX [IX_adjunto_ticket]          ON [adjunto]          ([ticketId])
CREATE INDEX [IX_adjunto_mensaje]         ON [adjunto]          ([mensajeId])
CREATE INDEX [IX_historial_ticket_fecha]  ON [historialTicket]  ([ticketId], [fechaCambio] DESC)
CREATE INDEX [IX_derivacion_ticket]       ON [derivacionTicket] ([ticketId])
CREATE INDEX [IX_notificacion_ticket]     ON [notificacion]     ([ticketId])
CREATE INDEX [IX_usuNotif_usuario_leido]  ON [usuarioNotificacion] ([usuarioId], [leidoFlg])

CREATE UNIQUE INDEX [UX_tokenPass_hash]   ON [TokenChangePass]  ([tokenHash])
CREATE INDEX [IX_tokenPass_usuario]       ON [TokenChangePass]  ([usuarioId])
CREATE INDEX [IX_intentoLogin_usuario]    ON [intentoLogin]     ([usuarioId], [fechaIntento] DESC)
CREATE INDEX [IX_intentoLogin_ip]         ON [intentoLogin]     ([ip], [fechaIntento] DESC)
CREATE INDEX [IX_histPass_usuario]        ON [historialPassword] ([usuarioId], [historialPassId] DESC)

CREATE INDEX [IX_logSistema_fecha]        ON [logSistema] ([fechaLog] DESC)
CREATE INDEX [IX_logSistema_usuario]      ON [logSistema] ([usuarioId], [fechaLog] DESC)
CREATE INDEX [IX_logSistema_modulo]       ON [logSistema] ([modulo], [accion], [fechaLog] DESC)
CREATE INDEX [IX_logSistema_entidad]      ON [logSistema] ([entidad], [entidadId])
GO

ALTER DATABASE SCOPED CONFIGURATION SET IDENTITY_CACHE = OFF
GO