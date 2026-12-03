import { useEffect, useRef, useState } from "react"
import { useNavigate } from "react-router-dom"
import { Bot, RotateCcw, Send } from "lucide-react"

import api from "../services/api"
import useAuth from "../hooks/useAuth"
import { COMUNAS, COMUNAS_POR_REGION } from "../data/ubicaciones"

import "../styles/Chatbot.css"

// Mismos límites que valida ticket-service al crear el ticket
const MAX_TITULO = 50
const MAX_DESCRIPCION = 1000

const PRIORIDADES = [
  { id: 1, nombre: "Baja" },
  { id: 2, nombre: "Media" },
  { id: 3, nombre: "Alta" },
  { id: 4, nombre: "Crítica" },
]

// Pasos de la conversación
const PASO = {
  TITULO: "titulo",
  DESCRIPCION: "descripcion",
  CLASIFICANDO: "clasificando",
  SUGERENCIA: "sugerencia",
  CATEGORIA: "categoria",
  SUBCATEGORIA: "subcategoria",
  TIPO: "tipo",
  PRIORIDAD: "prioridad",
  UBICACION: "ubicacion",
  UBICACION_EDITAR: "ubicacionEditar",
  CONFIRMAR: "confirmar",
  CREANDO: "creando",
  CREADO: "creado",
}

const SALUDO =
  "¡Hola! Soy el asistente de la Mesa de Ayuda. Cuéntame en pocas palabras qué problema tienes " +
  `(máx. ${MAX_TITULO} caracteres).`

const TICKET_VACIO = {
  titulo: "",
  descripcion: "",
  subcategoria: null, // { subcatId, subcategoria, categoriaId, categoria }
  iaSubcatSugerida: null,
  tipo: null, // { tipoTicketId, tipoTicket }
  prioridad: null, // { id, nombre }
  ubicacion: null, // { modo: "sucursal", sucursalId, texto } | { modo: "direccion", direccion, comuna, texto }
}

// El chatbot crea el ticket como "usuario" (para uno mismo): solo opciones activas y no exclusivas de admin
const disponible = item => item.activo === true && item.adminflg !== true

function nombreComuna(comunaId) {
  return COMUNAS.find(c => String(c.comunaId) === String(comunaId))?.comuna || ""
}

function textoSucursal(s) {
  return s.direccion ? `${s.sucursal} - ${s.direccion}` : s.sucursal
}

function mensajeError(error, porDefecto) {
  const data = error?.response?.data
  if (Array.isArray(data?.Error)) return `${data.Mensaje || porDefecto}: ${data.Error.join(", ")}`
  return data?.Mensaje || porDefecto
}


export default function Chatbot() {

  const navigate = useNavigate()
  const { user } = useAuth()

  const [mensajes, setMensajes] = useState([{ de: "bot", texto: SALUDO }])
  const [paso, setPaso] = useState(PASO.TITULO)
  const [texto, setTexto] = useState("")
  const [ticket, setTicket] = useState(TICKET_VACIO)
  const [ticketCreado, setTicketCreado] = useState(null)

  // Catálogos
  const [tipos, setTipos] = useState([])
  const [categorias, setCategorias] = useState([])
  const [subcategorias, setSubcategorias] = useState([])
  const [opcionesIa, setOpcionesIa] = useState([])
  const [ubicacionInfo, setUbicacionInfo] = useState(null)

  // Edición de la ubicación
  const [ubicacionForm, setUbicacionForm] = useState({ modo: "sucursal", sucursalId: "", direccion: "", comuna: "" })

  const subcatCache = useRef({})
  const finRef = useRef(null)
  const inputRef = useRef(null)
  const creandoRef = useRef(false)


  // Catálogos (tipos y categorías habilitados para el usuario)
  useEffect(() => {
    async function cargarCatalogos() {
      try {
        const [tiposRes, categoriasRes] = await Promise.all([
          api.get("/ticket/tipoticket"),
          api.get("/categoria"),
        ])
        setTipos((tiposRes.data.TipoTicket || []).filter(disponible))
        setCategorias((categoriasRes.data.Categorias || []).filter(disponible))
      } catch (error) {
        console.error("Error cargando catálogos:", error)
      }
    }
    cargarCatalogos()
  }, [])

  // Ubicación sugerida del solicitante (el propio usuario)
  const correoUsuario = (user?.email || "").trim()
  useEffect(() => {
    if (!correoUsuario) return
    async function cargarUbicacion() {
      try {
        const res = await api.get("/ticket/solicitante", { params: { correo: correoUsuario } })
        setUbicacionInfo(res.data.ubicacion || null)
      } catch (error) {
        console.error("Error cargando la ubicación:", error)
      }
    }
    cargarUbicacion()
  }, [correoUsuario])

  useEffect(() => {
    finRef.current?.scrollIntoView({ behavior: "smooth", block: "end" })
  }, [mensajes, paso])

  useEffect(() => {
    if (paso === PASO.TITULO || paso === PASO.DESCRIPCION) inputRef.current?.focus()
  }, [paso])


  // ---------- Datos ----------

  async function subcategoriasDe(categoriaId) {
    if (!subcatCache.current[categoriaId]) {
      const res = await api.get(`/categoria/subcategoria/${categoriaId}`)
      subcatCache.current[categoriaId] = (res.data.Subcategorias || []).filter(disponible)
    }
    return subcatCache.current[categoriaId]
  }


  // ---------- Conversación ----------

  function decir(...nuevos) {
    setMensajes(prev => [...prev, ...nuevos])
  }

  function bot(texto) {
    return { de: "bot", texto }
  }

  function usuario(texto) {
    return { de: "usuario", texto }
  }

  function reiniciar() {
    setMensajes([bot(SALUDO)])
    setPaso(PASO.TITULO)
    setTexto("")
    setTicket(TICKET_VACIO)
    setTicketCreado(null)
    setOpcionesIa([])
    setSubcategorias([])
  }

  function enviarTexto(e) {
    e.preventDefault()
    const valor = texto.trim()
    if (!valor) return

    if (paso === PASO.TITULO) {
      if (valor.length > MAX_TITULO) {
        decir(bot(`Es un poco largo 😅. Resúmelo en máximo ${MAX_TITULO} caracteres; los detalles me los cuentas después.`))
        return
      }
      setTicket(t => ({ ...t, titulo: valor }))
      setTexto("")
      decir(
        usuario(valor),
        bot("Entiendo. Ahora cuéntame más detalles: qué pasa, desde cuándo, qué equipo o sistema está afectado y si aparece algún mensaje de error.")
      )
      setPaso(PASO.DESCRIPCION)
      return
    }

    if (paso === PASO.DESCRIPCION) {
      if (valor.length > MAX_DESCRIPCION) {
        decir(bot(`El detalle no puede superar los ${MAX_DESCRIPCION} caracteres.`))
        return
      }
      setTicket(t => ({ ...t, descripcion: valor }))
      setTexto("")
      decir(usuario(valor), bot("Gracias. Déjame revisar a qué tipo de problema corresponde…"))
      clasificar(ticket.titulo, valor)
    }
  }

  async function clasificar(titulo, descripcion) {
    setPaso(PASO.CLASIFICANDO)

    try {
      const res = await api.post("/ia/clasificar", { titulo, descripcion, top: 3 })
      const ia = res.data

      // Solo se ofrecen subcategorías que el usuario puede elegir (activas y no exclusivas de admin)
      const candidatos = [ia.sugerencia, ...(ia.alternativas || [])].filter(Boolean)
      const permitidos = []
      for (const c of candidatos) {
        if (!categorias.some(cat => cat.categoriaId === c.categoriaId)) continue
        const subs = await subcategoriasDe(c.categoriaId)
        if (subs.some(s => s.subCatId === c.subcatId)) permitidos.push(c)
      }

      setTicket(t => ({ ...t, iaSubcatSugerida: ia.sugerencia?.subcatId ?? null }))

      if (ia.noCorresponde || permitidos.length === 0) {
        decir(bot("No logré identificar a qué subcategoría corresponde tu problema. Por favor elígela tú: primero la categoría."))
        setPaso(PASO.CATEGORIA)
        return
      }

      setOpcionesIa(permitidos)
      const [primero] = permitidos
      if (ia.sugerir && primero.subcatId === ia.sugerencia?.subcatId) {
        decir(bot(`Creo que tu ticket corresponde a «${primero.subcategoria}» (${primero.categoria}). ¿Es correcto? También puedes elegir otra opción.`))
      } else {
        decir(bot("No estoy completamente seguro. ¿Alguna de estas opciones describe tu problema?"))
      }
      setPaso(PASO.SUGERENCIA)

    } catch (error) {
      console.error("Error clasificando:", error)
      decir(bot(`${mensajeError(error, "El servicio de clasificación no está disponible")}. Elige la categoría manualmente.`))
      setPaso(PASO.CATEGORIA)
    }
  }

  function elegirSubcategoria(sub) {
    setTicket(t => ({ ...t, subcategoria: sub }))
    decir(usuario(`${sub.subcategoria} (${sub.categoria})`), bot("Perfecto. ¿Qué tipo de ticket es?"))
    setPaso(PASO.TIPO)
  }

  function clasificarManual() {
    decir(usuario("Ninguna corresponde"), bot("De acuerdo, elige la categoría de tu problema."))
    setPaso(PASO.CATEGORIA)
  }

  async function elegirCategoria(cat) {
    try {
      const subs = await subcategoriasDe(cat.categoriaId)
      setSubcategorias(subs.map(s => ({ ...s, categoria: cat.categoria })))
      decir(
        usuario(cat.categoria),
        bot(subs.length ? "Ahora elige la subcategoría." : "Esta categoría no tiene subcategorías disponibles. Elige otra.")
      )
      setPaso(subs.length ? PASO.SUBCATEGORIA : PASO.CATEGORIA)
    } catch (error) {
      console.error("Error cargando subcategorías:", error)
      decir(bot("No pude cargar las subcategorías. Intenta nuevamente."))
    }
  }

  function elegirTipo(tipo) {
    setTicket(t => ({ ...t, tipo }))
    decir(usuario(tipo.tipoTicket), bot("¿Qué prioridad tiene?"))
    setPaso(PASO.PRIORIDAD)
  }

  function elegirPrioridad(prioridad) {
    setTicket(t => ({ ...t, prioridad }))
    decir(usuario(prioridad.nombre))
    preguntarUbicacion()
  }


  // ---------- Ubicación ----------

  function ubicacionSugerida() {
    if (!ubicacionInfo) return null
    const sucursales = ubicacionInfo.sucursales || []
    const permiteDireccion = ubicacionInfo.permiteDireccion !== false

    if (ubicacionInfo.modoSugerido === "direccion" && permiteDireccion && ubicacionInfo.direccion && ubicacionInfo.comuna) {
      const comuna = nombreComuna(ubicacionInfo.comuna)
      return {
        modo: "direccion",
        direccion: ubicacionInfo.direccion,
        comuna: String(ubicacionInfo.comuna),
        texto: `Dirección: ${ubicacionInfo.direccion}${comuna ? `, ${comuna}` : ""}`,
      }
    }
    if (sucursales.length === 1) {
      return { modo: "sucursal", sucursalId: String(sucursales[0].sucursalId), texto: `Sucursal: ${textoSucursal(sucursales[0])}` }
    }
    return null
  }

  function preguntarUbicacion() {
    if (!ubicacionInfo) {
      decir(bot("No encontré una ubicación registrada para ti; el ticket se creará sin ubicación."))
      irAConfirmar({ ...ticket, ubicacion: null })
      return
    }
    const sugerida = ubicacionSugerida()
    if (sugerida) {
      setTicket(t => ({ ...t, ubicacion: sugerida }))
      decir(bot(`¿El problema es en esta ubicación? ${sugerida.texto}`))
      setPaso(PASO.UBICACION)
    } else {
      decir(bot("¿Dónde ocurre el problema? Indica la sucursal o la dirección."))
      editarUbicacion()
    }
  }

  function editarUbicacion() {
    const sucursales = ubicacionInfo?.sucursales || []
    const actual = ticket.ubicacion
    setUbicacionForm({
      modo: actual?.modo || (sucursales.length || ubicacionInfo?.permiteDireccion === false ? "sucursal" : "direccion"),
      sucursalId: actual?.sucursalId || "",
      direccion: actual?.direccion || ubicacionInfo?.direccion || "",
      comuna: actual?.comuna || (ubicacionInfo?.comuna ? String(ubicacionInfo.comuna) : ""),
    })
    setPaso(PASO.UBICACION_EDITAR)
  }

  function confirmarUbicacion() {
    decir(usuario("Sí, es correcta"))
    irAConfirmar(ticket)
  }

  function guardarUbicacion(e) {
    e.preventDefault()
    const f = ubicacionForm
    let ubicacion
    if (f.modo === "sucursal") {
      const s = (ubicacionInfo?.sucursales || []).find(x => String(x.sucursalId) === String(f.sucursalId))
      if (!s) return
      ubicacion = { modo: "sucursal", sucursalId: String(s.sucursalId), texto: `Sucursal: ${textoSucursal(s)}` }
    } else {
      if (!f.direccion.trim() || !f.comuna) return
      ubicacion = {
        modo: "direccion",
        direccion: f.direccion.trim(),
        comuna: f.comuna,
        texto: `Dirección: ${f.direccion.trim()}, ${nombreComuna(f.comuna)}`,
      }
    }
    setTicket(t => ({ ...t, ubicacion }))
    decir(usuario(ubicacion.texto))
    irAConfirmar({ ...ticket, ubicacion })
  }

  function irAConfirmar(datos) {
    decir(bot("Revisa el resumen de tu ticket. Si todo está bien, lo creo."))
    setTicket(t => ({ ...t, ubicacion: datos.ubicacion }))
    setPaso(PASO.CONFIRMAR)
  }


  // ---------- Creación ----------

  async function crearTicket() {
    if (creandoRef.current) return
    creandoRef.current = true
    setPaso(PASO.CREANDO)

    try {
      const fd = new FormData()
      fd.append("origen", "CHATBOT")
      fd.append("tituloTicket", ticket.titulo)
      fd.append("ticketDesc", ticket.descripcion)
      fd.append("subcategoriaTicket", ticket.subcategoria.subcatId)
      fd.append("tipoTicket", ticket.tipo.tipoTicketId)
      fd.append("prioridadTicket", ticket.prioridad.id)
      if (ticket.iaSubcatSugerida != null) fd.append("iaSubcatSugerida", ticket.iaSubcatSugerida)

      if (ticket.ubicacion?.modo === "sucursal") {
        fd.append("ubicacionTicket", ticket.ubicacion.sucursalId)
      } else if (ticket.ubicacion?.modo === "direccion") {
        fd.append("direccion", ticket.ubicacion.direccion)
        fd.append("comuna", ticket.ubicacion.comuna)
      }

      const res = await api.post("/ticket", fd)
      setTicketCreado({ id: res.data.ticketId, nro: res.data.NroTicket })
      decir(usuario("Crear ticket"), bot(`¡Listo! Creé el ticket ${res.data.NroTicket}. Te avisaremos por correo cuando cambie de estado.`))
      setPaso(PASO.CREADO)

    } catch (error) {
      console.error("Error creando ticket:", error)
      decir(bot(`${mensajeError(error, "No se pudo crear el ticket")}. Puedes intentarlo de nuevo.`))
      setPaso(PASO.CONFIRMAR)
    } finally {
      creandoRef.current = false
    }
  }


  // ---------- Vista ----------

  const escribiendo = paso === PASO.TITULO || paso === PASO.DESCRIPCION
  const limite = paso === PASO.TITULO ? MAX_TITULO : MAX_DESCRIPCION

  function renderOpciones() {
    switch (paso) {

      case PASO.CLASIFICANDO:
      case PASO.CREANDO:
        return <div className="chatbot-escribiendo"><span /><span /><span /></div>

      case PASO.SUGERENCIA:
        return (
          <div className="chatbot-opciones">
            {opcionesIa.map((o, i) => (
              <button key={o.subcatId} className={i === 0 ? "principal" : ""} onClick={() => elegirSubcategoria(o)}>
                {o.subcategoria} <small>{o.categoria}</small>
              </button>
            ))}
            <button className="secundaria" onClick={clasificarManual}>Ninguna corresponde, elegir manualmente</button>
          </div>
        )

      case PASO.CATEGORIA:
        return (
          <div className="chatbot-opciones">
            {categorias.map(c => (
              <button key={c.categoriaId} onClick={() => elegirCategoria(c)}>{c.categoria}</button>
            ))}
            {categorias.length === 0 && <p className="chatbot-aviso">No hay categorías disponibles.</p>}
          </div>
        )

      case PASO.SUBCATEGORIA:
        return (
          <div className="chatbot-opciones">
            {subcategorias.map(s => (
              <button
                key={s.subCatId}
                onClick={() => elegirSubcategoria({
                  subcatId: s.subCatId, subcategoria: s.subCat, categoriaId: s.categoriaId, categoria: s.categoria,
                })}
              >
                {s.subCat}
              </button>
            ))}
            <button className="secundaria" onClick={() => setPaso(PASO.CATEGORIA)}>Volver a categorías</button>
          </div>
        )

      case PASO.TIPO:
        return (
          <div className="chatbot-opciones">
            {tipos.map(t => (
              <button key={t.tipoTicketId} onClick={() => elegirTipo(t)}>{t.tipoTicket}</button>
            ))}
          </div>
        )

      case PASO.PRIORIDAD:
        return (
          <div className="chatbot-opciones">
            {PRIORIDADES.map(p => (
              <button key={p.id} onClick={() => elegirPrioridad(p)}>{p.nombre}</button>
            ))}
          </div>
        )

      case PASO.UBICACION:
        return (
          <div className="chatbot-opciones">
            <button className="principal" onClick={confirmarUbicacion}>Sí, es correcta</button>
            <button className="secundaria" onClick={() => { decir(usuario("Cambiar ubicación")); editarUbicacion() }}>
              Cambiar ubicación
            </button>
          </div>
        )

      case PASO.UBICACION_EDITAR:
        return renderUbicacionForm()

      case PASO.CONFIRMAR:
        return (
          <div className="chatbot-resumen">
            <dl>
              <dt>Problema</dt><dd>{ticket.titulo}</dd>
              <dt>Detalle</dt><dd className="detalle">{ticket.descripcion}</dd>
              <dt>Subcategoría</dt><dd>{ticket.subcategoria?.subcategoria} ({ticket.subcategoria?.categoria})</dd>
              <dt>Tipo</dt><dd>{ticket.tipo?.tipoTicket}</dd>
              <dt>Prioridad</dt><dd>{ticket.prioridad?.nombre}</dd>
              <dt>Ubicación</dt><dd>{ticket.ubicacion?.texto || "Sin ubicación"}</dd>
            </dl>
            <div className="chatbot-opciones">
              <button className="principal" onClick={crearTicket}>Crear ticket</button>
              {ubicacionInfo && (
                <button className="secundaria" onClick={editarUbicacion}>Cambiar ubicación</button>
              )}
              <button className="secundaria" onClick={reiniciar}>Empezar de nuevo</button>
            </div>
          </div>
        )

      case PASO.CREADO:
        return (
          <div className="chatbot-opciones">
            <button className="principal" onClick={() => navigate(`/tickets/${ticketCreado.id}`)}>
              Ver ticket {ticketCreado?.nro}
            </button>
            <button className="secundaria" onClick={reiniciar}>Crear otro ticket</button>
          </div>
        )

      default:
        return null
    }
  }

  function renderUbicacionForm() {
    const sucursales = ubicacionInfo?.sucursales || []
    const permiteDireccion = ubicacionInfo?.permiteDireccion !== false
    const f = ubicacionForm
    const cambiar = (campo, valor) => setUbicacionForm(prev => ({ ...prev, [campo]: valor }))

    return (
      <form className="chatbot-ubicacion" onSubmit={guardarUbicacion}>
        {permiteDireccion && (
          <div className="chatbot-ubicacion-modo">
            <label>
              <input type="radio" checked={f.modo === "sucursal"} onChange={() => cambiar("modo", "sucursal")} />
              Sucursal
            </label>
            <label>
              <input type="radio" checked={f.modo === "direccion"} onChange={() => cambiar("modo", "direccion")} />
              Dirección
            </label>
          </div>
        )}

        {f.modo === "sucursal" ? (
          <select value={f.sucursalId} onChange={e => cambiar("sucursalId", e.target.value)} required>
            <option value="">{sucursales.length ? "Seleccionar sucursal" : "Sin sucursales disponibles"}</option>
            {sucursales.map(s => (
              <option key={s.sucursalId} value={s.sucursalId}>{textoSucursal(s)}</option>
            ))}
          </select>
        ) : (
          <>
            <input
              type="text"
              placeholder="Dirección"
              value={f.direccion}
              onChange={e => cambiar("direccion", e.target.value)}
              maxLength={255}
              autoComplete="off"
              required
            />
            <select value={f.comuna} onChange={e => cambiar("comuna", e.target.value)} required>
              <option value="">Comuna</option>
              {COMUNAS_POR_REGION.map(region => (
                <optgroup key={region.regionId} label={region.region}>
                  {region.comunas.map(c => (
                    <option key={c.comunaId} value={c.comunaId}>{c.comuna}</option>
                  ))}
                </optgroup>
              ))}
            </select>
          </>
        )}

        <button type="submit" className="principal">Usar esta ubicación</button>
      </form>
    )
  }

  return (
    <div className="chatbot-page">
      <div className="chatbot-card">

        <header className="chatbot-header">
          <div className="chatbot-header-titulo">
            <span className="chatbot-avatar"><Bot size={20} /></span>
            <div>
              <h1>Asistente de tickets</h1>
              <p>Describe tu problema y te ayudo a clasificarlo y crear el ticket.</p>
            </div>
          </div>
          <button className="chatbot-reiniciar" onClick={reiniciar} title="Empezar de nuevo" disabled={paso === PASO.CREANDO}>
            <RotateCcw size={16} /> Reiniciar
          </button>
        </header>

        <div className="chatbot-mensajes">
          {mensajes.map((m, i) => (
            <div key={i} className={`chatbot-mensaje ${m.de}`}>
              {m.de === "bot" && <span className="chatbot-avatar pequeno"><Bot size={14} /></span>}
              <div className="chatbot-burbuja">{m.texto}</div>
            </div>
          ))}
          <div className="chatbot-acciones">{renderOpciones()}</div>
          <div ref={finRef} />
        </div>

        <form className="chatbot-entrada" onSubmit={enviarTexto}>
          {paso === PASO.DESCRIPCION ? (
            <textarea
              ref={inputRef}
              value={texto}
              onChange={e => setTexto(e.target.value)}
              onKeyDown={e => {
                if (e.key === "Enter" && !e.shiftKey) enviarTexto(e)
              }}
              placeholder="Describe el problema con detalle (Shift+Enter para salto de línea)"
              rows={3}
            />
          ) : (
            <input
              ref={inputRef}
              type="text"
              value={texto}
              onChange={e => setTexto(e.target.value)}
              placeholder={escribiendo ? "Escribe tu problema en pocas palabras" : "Elige una opción arriba"}
              disabled={!escribiendo}
            />
          )}
          {escribiendo && (
            <span className={`chatbot-contador ${texto.trim().length > limite ? "excedido" : ""}`}>
              {texto.trim().length}/{limite}
            </span>
          )}
          <button type="submit" disabled={!escribiendo || !texto.trim()} title="Enviar">
            <Send size={18} />
          </button>
        </form>

      </div>
    </div>
  )
}
