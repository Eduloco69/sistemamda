CREATE OR ALTER VIEW v_lista_tickets as (
    SELECT [ticketId]
          ,[NroTicket]
          ,[tituloTicket]
          ,b.[estadoTicketId]
          ,b.[estadoTicket]
          ,c.[tipoTicketId]
          ,c.[tipoTicket]
          ,d.[idPrioridad]
          ,d.[prioridadTicket]
          ,f.[categoriaId]
          ,f.[categoria]
          ,f.[color]
          ,e.subCat
          ,e.subCatId
          ,a.usuarioSolicitudTicket
          ,CASE 
            WHEN a.usuarioSolicitudTicket IS NOT NULL 
                THEN CONCAT(sol.userNom,' ',sol.userApPat,' ',sol.userApMat)
            ELSE soli.nombre
           END as usuarioSolicitante
          ,a.usuarioTicketAsignado
          ,CASE 
            WHEN a.usuarioTicketAsignado IS NOT NULL 
                THEN CONCAT(asig.userNom,' ',asig.userApPat,' ',asig.userApMat)
            ELSE 'Sin Asignar'
           END as usuarioAsignado
          ,[fechaCreacionTicket]
      FROM [MesaDeAyuda].[dbo].[ticket] a 
      LEFT JOIN [MesaDeAyuda].[dbo].[estadoTicket] b
        ON (a.estadoTicket = b.estadoTicketId)
      LEFT JOIN [MesaDeAyuda].[dbo].[tipoTicket] c
        ON (a.tipoTicket = c.tipoTicketId)
      LEFT JOIN [MesaDeAyuda].[dbo].[prioridadTicket] d
        ON (a.prioridadTicket = d.idPrioridad)
      LEFT JOIN [MesaDeAyuda].[dbo].[subCategoriaTicket] e
        ON (a.subcategoriaTicket = e.subCatId)
      LEFT JOIN [MesaDeAyuda].[dbo].[categoria] f
        ON (e.categoriaId = f.categoriaId)
      LEFT JOIN [MesaDeAyuda].[dbo].[usuario] sol
        ON (a.usuarioSolicitudTicket = sol.userId)
      LEFT JOIN [MesaDeAyuda].[dbo].[solicitante] soli
        ON (a.solicitanteTicket = soli.solicitanteId)
      LEFT JOIN [MesaDeAyuda].[dbo].[usuario] asig
        ON (a.usuarioTicketAsignado = asig.userId)
      LEFT JOIN [MesaDeAyuda].[dbo].[usuario] crea
        ON (a.usuarioTicketCreacion = crea.userId)
)
GO

CREATE OR ALTER VIEW v_detalle_tickets as (
    SELECT [ticketId]
          ,[NroTicket]
          ,[tituloTicket]
          ,b.[estadoTicketId]
          ,b.[estadoTicket]
          ,c.[tipoTicketId]
          ,c.[tipoTicket]
          ,d.[idPrioridad]
          ,d.[prioridadTicket]
          ,f.color
          ,f.[categoriaId]
          ,f.[categoria]
          ,e.subCat
          ,e.subCatId
          ,CASE
            WHEN a.ubicacionTicket IS NOT NULL
                THEN suc.sucursal
            WHEN a.direccion IS NOT NULL AND a.comuna IS NOT NULL
                THEN CONCAT(a.direccion,', ', com.comuna)
            ELSE null
           END as 'ubicacion'
          ,CASE
            WHEN a.usuarioSolicitudTicket IS NOT NULL
                THEN a.usuarioSolicitudTicket
            ELSE a.solicitanteTicket
            END as 'usuarioSolicitudTicket'
          ,CASE
            WHEN a.usuarioSolicitudTicket IS NOT NULL
                THEN 'Interno'
            ELSE 'Externo'
            END as 'TipoUsuarioSolicitante'
          ,CASE 
            WHEN a.usuarioSolicitudTicket IS NOT NULL 
                THEN CONCAT(sol.userNom,' ',sol.userApPat,' ',sol.userApMat)
            ELSE soli.nombre
           END as usuarioSolicitante
          ,a.usuarioTicketAsignado
          ,CASE 
            WHEN a.usuarioTicketAsignado IS NOT NULL 
                THEN CONCAT(asig.userNom,' ',asig.userApPat,' ',asig.userApMat)
            ELSE 'Sin Asignar'
           END as usuarioAsignado
          ,[fechaCreacionTicket]
          ,[fechaActualizacionTicket]
      FROM [MesaDeAyuda].[dbo].[ticket] a 
      LEFT JOIN [MesaDeAyuda].[dbo].[estadoTicket] b
        ON (a.estadoTicket = b.estadoTicketId)
      LEFT JOIN [MesaDeAyuda].[dbo].[tipoTicket] c
        ON (a.tipoTicket = c.tipoTicketId)
      LEFT JOIN [MesaDeAyuda].[dbo].[prioridadTicket] d
        ON (a.prioridadTicket = d.idPrioridad)
      LEFT JOIN [MesaDeAyuda].[dbo].[subCategoriaTicket] e
        ON (a.subcategoriaTicket = e.subCatId)
      LEFT JOIN [MesaDeAyuda].[dbo].[categoria] f
        ON (e.categoriaId = f.categoriaId)
      LEFT JOIN [MesaDeAyuda].[dbo].[usuario] sol
        ON (a.usuarioSolicitudTicket = sol.userId)
      LEFT JOIN [MesaDeAyuda].[dbo].[solicitante] soli
        ON (a.solicitanteTicket = soli.solicitanteId)
      LEFT JOIN [MesaDeAyuda].[dbo].[usuario] asig
        ON (a.usuarioTicketAsignado = asig.userId)
      LEFT JOIN [MesaDeAyuda].[dbo].[usuario] crea
        ON (a.usuarioTicketCreacion = crea.userId)
      LEFT JOIN [MesaDeAyuda].[dbo].[sucursal] suc
        ON (a.ubicacionTicket = suc.sucursalId)
      LEFT JOIN [MesaDeAyuda].[dbo].[comunas] com
        ON (a.comuna = com.comunaId)
)
GO

CREATE OR ALTER VIEW v_tickets_por_estado as (
    SELECT  a.estadoTicketId,
            a.estadoTicket, 
            count(b.ticketId) as 'CantTickets'
      FROM [MesaDeAyuda].[dbo].[estadoTicket] a
      LEFT JOIN [MesaDeAyuda].[dbo].[ticket] b
	    ON a.estadoTicketId = b.estadoTicket
      GROUP BY  estadoTicketId,
                a.estadoTicket
)
GO

CREATE OR ALTER VIEW v_tickets_hoy as (
    SELECT count(*) as 'TicketsHoy' 
    FROM [MesaDeAyuda].[dbo].[ticket] 
    WHERE convert(varchar(10), fechaCreacionTicket, 102) = convert(varchar(10), getdate(), 102)
)
GO

CREATE OR ALTER VIEW v_tickets_ultimos_30_dias AS 
WITH ultimos_30_dias AS (
    SELECT 
        CAST(DATEADD(DAY, -29, GETDATE()) AS DATE) AS fecha

    UNION ALL

    SELECT 
        DATEADD(DAY, 1, fecha)
    FROM ultimos_30_dias
    WHERE fecha < CAST(GETDATE() AS DATE)
),
tickets_por_dia AS (
    SELECT
        CAST(fechaCreacionTicket AS DATE) AS fecha,
        COUNT(*) AS cantidad
    FROM [MesaDeAyuda].[dbo].[ticket]
    WHERE fechaCreacionTicket >= DATEADD(DAY, -30, GETDATE())
    GROUP BY CAST(fechaCreacionTicket AS DATE)
)
SELECT
    d.fecha,
    ISNULL(t.cantidad, 0) AS 'CantTickets'
FROM ultimos_30_dias d
LEFT JOIN tickets_por_dia t
    ON d.fecha = t.fecha
GO

CREATE OR ALTER VIEW v_tickets_por_categoria AS 
SELECT	a.categoriaId,		
		a.categoria,
		count(c.ticketId) as 'CantTickets'
FROM [MesaDeAyuda].[dbo].[categoria] a
LEFT JOIN [MesaDeAyuda].[dbo].[subCategoriaTicket] b 
	ON (b.categoriaId = a.categoriaId)
LEFT JOIN [MesaDeAyuda].[dbo].[ticket] c
	ON (b.subCatId = c.subcategoriaTicket)
GROUP BY	a.categoriaId,		
			a.categoria
GO

CREATE OR ALTER VIEW v_info_ticket_mail AS (
    SELECT t.ticketId as 'ticket_id',
           CASE 
            WHEN t.usuarioSolicitudTicket is not null THEN u.userNom + ' ' + u.userApPat
            ELSE s.nombre
           END as 'nombre_usuario',
           COALESCE(u.userMail, s.correo) as 'correo',
           t.NroTicket as 'nro_ticket',
           t.tituloTicket as 'titulo_ticket',
           c.categoria as 'categoria',
           sc.subCat as 'subcategoria',
           tt.tipoTicket as 'tipo_ticket',
           t.fechaCreacionTicket as 'fecha_creacion'
      FROM [MesaDeAyuda].[dbo].[ticket] t
      LEFT JOIN [MesaDeAyuda].[dbo].[usuario] u
        ON (t.usuarioSolicitudTicket = u.userId)
      LEFT JOIN [MesaDeAyuda].[dbo].[solicitante] s
        ON (t.solicitanteTicket = s.solicitanteId)
      LEFT JOIN [MesaDeAyuda].[dbo].subCategoriaTicket sc
        ON (t.subcategoriaTicket = sc.subCatId)
      LEFT JOIN [MesaDeAyuda].[dbo].categoria c
        ON (sc.categoriaId = c.categoriaId)
      LEFT JOIN [MesaDeAyuda].[dbo].tipoTicket tt
        ON (t.tipoTicket = tt.tipoTicketId)
)
GO

CREATE OR ALTER VIEW v_derivaciones_tickets AS (
    SELECT  [derivacionId]
            ,[ticketId]
            ,e.[empresaId]
            ,e.nomEmpresa
            ,e.color
            ,[nroTicket]
            ,[fechaDerivacion]
            ,[comentario]
            ,[fechaFinalizacion]
            ,[derivacionFinalizada]
    FROM [MesaDeAyuda].[dbo].[derivacionTicket] dt
    LEFT JOIN [MesaDeAyuda].[dbo].[empresas] e 
        ON (dt.empresaId = e.empresaId)
    WHERE dt.[activo] = 1
)
GO

CREATE OR ALTER VIEW v_solicitantes AS (
    SELECT userId 
          ,'Interno' as TipoUsuario
          ,[userMail]
          ,[userTelMovil]
          ,[userTelFijo]
          ,u.[departamentoId]
          ,d.nombre as 'NombreDepartamento'
      FROM [MesaDeAyuda].[dbo].[usuario] u
      LEFT JOIN [MesaDeAyuda].[dbo].[departamento] d 
        ON (u.departamentoId = d.departamentoId)
    UNION ALL
    SELECT [solicitanteId]
          ,'Externo' as TipoUsuario
          ,[correo]
          ,[telefono]
          ,NULL
          ,NULL
          ,NULL
      FROM [MesaDeAyuda].[dbo].[solicitante]
)
GO