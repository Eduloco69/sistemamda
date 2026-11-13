import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import api from "../services/api";
import useAuth from "../hooks/useAuth";
import { COMUNAS_POR_REGION } from "../data/ubicaciones";

import "../styles/CreateTicket.css";

export default function CreateTicket() {

    const navigate = useNavigate();
    const { hasPermission, user } = useAuth();

    const [tipos, setTipos] = useState([]);
    const [categorias, setCategorias] = useState([]);
    const [subcategorias, setSubcategorias] = useState([]);
    const [tecnicos, setTecnicos] = useState([]);
    const [files, setFiles] = useState([]);

    const [solicitanteTipo, setSolicitanteTipo] = useState("");
    const [usuarioEncontrado, setUsuarioEncontrado] = useState("");

    // Ubicación del ticket: se registra la sucursal O la dirección (con comuna), nunca ambas
    const [ubicacionInfo, setUbicacionInfo] = useState(null);
    const [ubicacionModo, setUbicacionModo] = useState("sucursal");

    const [form, setForm] = useState({
        tituloTicket: "",
        ticketDesc: "",
        tipoTicketId: "",
        categoriaId: "",
        subCatId: "",
        prioridadTicketId: "",
        correo: "",
        nombre: "",
        telefono: "",
        tecnicoId: "",
        sucursalId: "",
        direccion: "",
        comuna: ""
    });

    const [creandoTicket, setCreandoTicket] = useState(false)
    const creandoTicketRef = useRef(false)

    const esAdmin = hasPermission("CREAR_TICKETS_ADMIN");
    const esTecnico = hasPermission("CREAR_TICKET_TEC");
    const esUsuario = hasPermission("CREAR_TICKETS");

    const modo = esAdmin
        ? "admin"
        : esTecnico
            ? "tecnico"
            : esUsuario
                ? "usuario"
                : null;


    useEffect(() => {

        if (!modo) {
            navigate("/dashboard");
            return;
        }

        loadInitialData();

    }, [modo]);

    // Solicitante: consulta su propio correo apenas ingresa para sugerir la ubicación
    useEffect(() => {
        if (modo === "usuario") {
            cargarUbicacionPropia();
        }
    }, [modo, user?.userMail]);


    async function loadInitialData() {

        try {

            const [tiposRes, categoriasRes] = await Promise.all([
                api.get("/ticket/tipoticket"),
                api.get("/categoria")
            ]);

            const tiposTicketActivos = (
                tiposRes.data.TipoTicket || []
            ).filter(tipoTickets => {

                if (tipoTickets.activo !== true) {
                    return false
                }

                if (!esAdmin && tipoTickets.adminflg === true) {
                    return false
                }

                return true
            })
            
            setTipos(tiposTicketActivos)

            const categoriasActivas = (
                categoriasRes.data.Categorias || []
            ).filter(categoria => {

                if (categoria.activo !== true) {
                    return false;
                }

                if (!esAdmin && categoria.adminflg === true) {
                    return false;
                }

                return true;
            });

            setCategorias(categoriasActivas);

            if (modo === "admin") {

                const tecnicosRes = await api.get("/ticket/tecnico");

                setTecnicos(
                    tecnicosRes.data.Tecnicos || []
                );
            }

        } catch (error) {

            console.error(
                "Error cargando datos iniciales:",
                error
            );
        }
    }

    async function handleCategoria(e) {
        const categoriaId = e.target.value;
        setForm(prev => ({
            ...prev,
            categoriaId,
            subCatId: ""
        }));

        setSubcategorias([]);

        if (!categoriaId) {
            return;
        }

        try {
            const response = await api.get(
                `/categoria/subcategoria/${categoriaId}`
            );

            const subCatActivas = (
                response.data.Subcategorias || []
            ).filter(subcategoria => {

                if (subcategoria.activo !== true) {
                    return false;
                }

                if (!esAdmin && subcategoria.adminflg === true) {
                    return false;
                }

                return true;
            });

            setSubcategorias(
                subCatActivas
            );

        } catch (error) {

            console.error(
                "Error cargando subcategorías:",
                error
            );
        }
    }

    function handleChange(e) {

        const {
            name,
            value
        } = e.target;

        setForm(prev => ({
            ...prev,
            [name]: value
        }));


        if (name === "correo") {

            setSolicitanteTipo("");
            setUsuarioEncontrado("");
            limpiarUbicacion();

            setForm(prev => ({
                ...prev,
                nombre: "",
                telefono: ""
            }));
        }
    }

    function limpiarUbicacion() {
        setUbicacionInfo(null);
        setUbicacionModo("sucursal");

        setForm(prev => ({
            ...prev,
            sucursalId: "",
            direccion: "",
            comuna: ""
        }));
    }

    function aplicarUbicacion(info) {

        if (!info) {
            limpiarUbicacion();
            return;
        }

        const sucursales = info.sucursales || [];
        const permiteDireccion = info.permiteDireccion !== false;

        setUbicacionInfo({
            ...info,
            sucursales,
            permiteDireccion
        });

        setUbicacionModo(
            info.modoSugerido === "direccion" && permiteDireccion
                ? "direccion"
                : "sucursal"
        );

        setForm(prev => ({
            ...prev,
            sucursalId: sucursales.length === 1
                ? String(sucursales[0].sucursalId)
                : "",
            direccion: permiteDireccion && info.direccion
                ? info.direccion
                : "",
            comuna: permiteDireccion && info.comuna
                ? String(info.comuna)
                : ""
        }));
    }

    async function cargarUbicacionPropia() {

        const correoPropio = (
            user?.userMail || user?.email || ""
        ).trim();

        if (!correoPropio) {
            return;
        }

        try {

            const response = await api.get(
                "/ticket/solicitante",
                {
                    params: {
                        correo: correoPropio
                    }
                }
            );

            aplicarUbicacion(response.data.ubicacion);

        } catch (error) {

            console.error(
                "Error cargando la ubicación:",
                error
            );
        }
    }

    async function buscarSolicitante() {

        const correo = form.correo.trim();

        if (!correo) {
            return;
        }

        try {

            const response = await api.get(
                "/ticket/solicitante",
                {
                    params: {
                        correo
                    }
                }
            );

            const data = response.data;

            aplicarUbicacion(data.ubicacion);

            setSolicitanteTipo(
                data.tipo || ""
            );

            if (
                data.tipo === "SOLICITANTE_EXISTENTE"
            ) {

                setForm(prev => ({
                    ...prev,
                    nombre: data.nombre || "",
                    telefono: data.telefono || ""
                }));

                return;
            }

            if (
                data.tipo === "SOLICITANTE_NUEVO"
            ) {

                setForm(prev => ({
                    ...prev,
                    nombre: "",
                    telefono: ""
                }));

                return;
            }

            if (
                data.tipo === "USUARIO"
            ) {

                setUsuarioEncontrado(
                    data.nombre || ""
                );

                setForm(prev => ({
                    ...prev,
                    nombre: data.nombre || "",
                    telefono: ""
                }));

                return;
            }

        } catch (error) {

            console.error(
                "Error buscando solicitante:",
                error
            );
        }
    }

    function handleFiles(e) {
        const nuevosArchivos = Array.from(e.target.files || []);

        // Permite agregar archivos en varias selecciones sin reemplazar los anteriores.
        setFiles(prev => [...prev, ...nuevosArchivos]);

        // Permite volver a seleccionar el mismo archivo si se quitó de la lista.
        e.target.value = "";
    }

    function eliminarArchivo(indexEliminar) {
        setFiles(prev => prev.filter((_, index) => index !== indexEliminar));
    }

    async function handleSubmit(e) {
        e.preventDefault();

        if (creandoTicketRef.current) return

        creandoTicketRef.current = true
        setCreandoTicket(true)

        try {

            const formData = new FormData();

            if (ubicacionInfo) {

                if (ubicacionModo === "sucursal") {

                    if (form.sucursalId) {
                        formData.append(
                            "ubicacionTicket",
                            form.sucursalId
                        );
                    }

                } else {

                    formData.append(
                        "direccion",
                        form.direccion.trim()
                    );

                    formData.append(
                        "comuna",
                        form.comuna
                    );
                }
            }

            formData.append(
                "tituloTicket",
                form.tituloTicket
            );

            formData.append(
                "ticketDesc",
                form.ticketDesc
            );

            formData.append(
                "tipoTicket",
                form.tipoTicketId
            );

            formData.append(
                "prioridadTicket",
                form.prioridadTicketId
            );

            formData.append(
                "subcategoriaTicket",
                form.subCatId
            );

            files.forEach(file => {

                formData.append(
                    "files",
                    file
                );
            });

            if (modo === "tecnico") {

                const solicitanteInfo = {
                    correo: form.correo.trim()
                };


                if (
                    solicitanteTipo === "SOLICITANTE_EXISTENTE" ||
                    solicitanteTipo === "SOLICITANTE_NUEVO"
                ) {

                    solicitanteInfo.nombre =
                        form.nombre.trim();

                    solicitanteInfo.telefono =
                        form.telefono.trim();
                }


                formData.append(
                    "solicitanteInfo",
                    JSON.stringify(
                        solicitanteInfo
                    )
                );
            }

            if (modo === "admin") {
                if (form.tecnicoId) {

                    formData.append(
                        "usuarioTicketAsignado",
                        form.tecnicoId
                    );
                }

                const solicitanteInfo = {
                    correo: form.correo.trim()
                };

                if (
                    solicitanteTipo === "SOLICITANTE_EXISTENTE" ||
                    solicitanteTipo === "SOLICITANTE_NUEVO"
                ) {

                    solicitanteInfo.nombre =
                        form.nombre.trim();

                    solicitanteInfo.telefono =
                        form.telefono.trim();
                }


                formData.append(
                    "solicitanteInfo",
                    JSON.stringify(
                        solicitanteInfo
                    )
                );
            }

            const response = await api.post(
                "/ticket",
                formData,
                {
                    headers: {
                        "Content-Type":
                            "multipart/form-data"
                    }
                }
            );

            if (response.status === 200) {

                alert(
                    response.data.Mensaje ||
                    "Ticket creado correctamente"
                );

                navigate(
                    `/tickets/${response.data.ticketId}`
                );
            }

        } catch (error) {

            console.error(
                "Error creando ticket:",
                error
            );

            const data =
                error.response?.data;

            if (data?.Error) {

                const errores =
                    Array.isArray(data.Error)
                        ? data.Error.join("\n")
                        : data.Error;

                alert(
                    data.Mensaje
                        ? `${data.Mensaje}\n\n${errores}`
                        : errores
                );

                return;
            }

            if (data?.Mensaje) {

                alert(
                    data.Mensaje
                );

                return;
            }
            alert(
                "Ocurrió un error al crear el ticket"
            );
        } finally {
            creandoTicketRef.current = false
            setCreandoTicket(false)
        }
    }

    if (!modo) {
        return null;
    }

    return (
        <div className="create-ticket-page">

            <div className="create-ticket-card">

                <h1>
                    Crear Ticket
                </h1>


                <form onSubmit={handleSubmit}>
                    <fieldset className="create-ticket-fields" disabled={creandoTicket}>
                    <div className="form-group">

                        <label>
                            Título
                        </label>

                        <input
                            type="text"
                            name="tituloTicket"
                            value={form.tituloTicket}
                            onChange={handleChange}
                            maxLength="40"
                            autoComplete="off"
                            required
                        />

                    </div>


                    <div className="form-group">

                        <label>
                            Descripción
                        </label>

                        <textarea
                            name="ticketDesc"
                            rows="3"
                            placeholder="Descríbenos tu problema"
                            value={form.ticketDesc}
                            onChange={handleChange}
                            maxLength="250"
                            required
                        />

                    </div>

                    <div className="grid-3">

                        <select
                            name="tipoTicketId"
                            value={form.tipoTicketId}
                            onChange={handleChange}
                            required
                        >

                            <option value="">
                                Tipo Ticket
                            </option>

                            {tipos.map(tipo => (

                                <option
                                    key={tipo.tipoTicketId}
                                    value={tipo.tipoTicketId}
                                >
                                    {tipo.tipoTicket}
                                </option>

                            ))}

                        </select>


                        <select
                            name="categoriaId"
                            value={form.categoriaId}
                            onChange={handleCategoria}
                            required
                        >

                            <option value="">
                                Categoría
                            </option>

                            {categorias.map(categoria => (

                                <option
                                    key={categoria.categoriaId}
                                    value={categoria.categoriaId}
                                >
                                    {categoria.categoria}
                                </option>

                            ))}

                        </select>


                        <select
                            name="subCatId"
                            value={form.subCatId}
                            onChange={handleChange}
                            required
                        >

                            <option value="">
                                Subcategoría
                            </option>

                            {subcategorias.map(sub => (

                                <option
                                    key={sub.subCatId}
                                    value={sub.subCatId}
                                >
                                    {sub.subCat}
                                </option>

                            ))}

                        </select>

                    </div>

                    <div className="form-group">

                        <label>
                            Prioridad
                        </label>

                        <select
                            name="prioridadTicketId"
                            value={form.prioridadTicketId}
                            onChange={handleChange}
                            required
                        >

                            <option value="">
                                Seleccionar prioridad
                            </option>

                            <option value="1">
                                Baja
                            </option>

                            <option value="2">
                                Media
                            </option>

                            <option value="3">
                                Alta
                            </option>

                            <option value="4">
                                Crítica
                            </option>

                        </select>

                    </div>


                    {(modo === "tecnico" || modo === "admin") && (

                        <>

                            <h3>
                                Solicitante
                            </h3>


                            <div className="grid-1">

                                <input
                                    type="email"
                                    name="correo"
                                    placeholder="Correo electrónico"
                                    value={form.correo}
                                    onChange={handleChange}
                                    onBlur={buscarSolicitante}
                                    required
                                />

                                {solicitanteTipo ===
                                    "SOLICITANTE_EXISTENTE" && (

                                    <div className="grid-2">

                                        <input
                                            type="text"
                                            name="nombre"
                                            placeholder="Nombre"
                                            value={form.nombre}
                                            onChange={handleChange}
                                            required
                                        />

                                        <input
                                            type="text"
                                            name="telefono"
                                            placeholder="Teléfono"
                                            value={form.telefono}
                                            onChange={handleChange}
                                            required
                                        />

                                    </div>
                                )}

                                {solicitanteTipo ===
                                    "SOLICITANTE_NUEVO" && (

                                    <div className="grid-2">

                                        <input
                                            type="text"
                                            name="nombre"
                                            placeholder="Nombre"
                                            value={form.nombre}
                                            onChange={handleChange}
                                            required
                                        />

                                        <input
                                            type="text"
                                            name="telefono"
                                            placeholder="Teléfono"
                                            value={form.telefono}
                                            onChange={handleChange}
                                            required
                                        />

                                    </div>
                                )}

                                {solicitanteTipo === "USUARIO" && (

                                    <div className="usuario-info">
                                        {usuarioEncontrado}
                                    </div>

                                )}

                            </div>

                        </>

                    )}

                    {ubicacionInfo && (

                        <>

                            <h3>
                                Ubicación del ticket
                            </h3>

                            <div className="form-group">

                                <div style={{ display: "flex", gap: "1.25rem", marginBottom: "0.5rem" }}>

                                    <label style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
                                        <input
                                            type="radio"
                                            name="ubicacionModo"
                                            value="sucursal"
                                            checked={ubicacionModo === "sucursal"}
                                            onChange={() => setUbicacionModo("sucursal")}
                                            style={{ width: "auto" }}
                                        />
                                        Sucursal
                                    </label>

                                    {ubicacionInfo.permiteDireccion && (
                                        <label style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
                                            <input
                                                type="radio"
                                                name="ubicacionModo"
                                                value="direccion"
                                                checked={ubicacionModo === "direccion"}
                                                onChange={() => setUbicacionModo("direccion")}
                                                style={{ width: "auto" }}
                                            />
                                            Dirección
                                        </label>
                                    )}

                                </div>

                                {ubicacionModo === "sucursal" ? (

                                    <select
                                        name="sucursalId"
                                        value={form.sucursalId}
                                        onChange={handleChange}
                                        required
                                    >

                                        <option value="">
                                            {ubicacionInfo.sucursales.length
                                                ? "Seleccionar sucursal"
                                                : "Sin sucursales disponibles"}
                                        </option>

                                        {ubicacionInfo.sucursales.map(sucursal => (

                                            <option
                                                key={sucursal.sucursalId}
                                                value={sucursal.sucursalId}
                                            >
                                                {sucursal.sucursal}
                                                {sucursal.direccion
                                                    ? ` - ${sucursal.direccion}`
                                                    : ""}
                                            </option>

                                        ))}

                                    </select>

                                ) : (

                                    <div className="grid-2">

                                        <input
                                            type="text"
                                            name="direccion"
                                            placeholder="Dirección"
                                            value={form.direccion}
                                            onChange={handleChange}
                                            maxLength="255"
                                            autoComplete="off"
                                            required
                                        />

                                        <select
                                            name="comuna"
                                            value={form.comuna}
                                            onChange={handleChange}
                                            required
                                        >

                                            <option value="">
                                                Comuna
                                            </option>

                                            {COMUNAS_POR_REGION.map(region => (

                                                <optgroup
                                                    key={region.regionId}
                                                    label={region.region}
                                                >

                                                    {region.comunas.map(comuna => (

                                                        <option
                                                            key={comuna.comunaId}
                                                            value={comuna.comunaId}
                                                        >
                                                            {comuna.comuna}
                                                        </option>

                                                    ))}

                                                </optgroup>

                                            ))}

                                        </select>

                                    </div>

                                )}

                            </div>

                        </>

                    )}

                    {modo === "admin" && (

                        <div className="form-group">

                            <label>
                                Asignar técnico
                            </label>

                            <select
                                name="tecnicoId"
                                value={form.tecnicoId}
                                onChange={handleChange}
                            >

                                <option value="">
                                    Sin asignar
                                </option>

                                {tecnicos.map(tecnico => (

                                    <option
                                        key={tecnico.userId}
                                        value={tecnico.userId}
                                    >
                                        {tecnico.Nombre}
                                    </option>

                                ))}

                            </select>

                        </div>

                    )}

                    <div className="upload-section">

                        <label>
                            Adjuntar archivos
                        </label>

                        <input
                            type="file"
                            multiple
                            onChange={handleFiles}
                        />

                    </div>

                    {files.length > 0 && (
                        <div className="file-list" aria-label="Archivos adjuntos">
                            {files.map((file, index) => (
                                <div
                                    className="file-item"
                                    key={`${file.name}-${file.size}-${file.lastModified}-${index}`}
                                >
                                    <div className="file-info">
                                        <span className="file-name" title={file.name}>
                                            {file.name}
                                        </span>
                                        <span className="file-size">
                                            {(file.size / 1024).toFixed(1)} KB
                                        </span>
                                    </div>

                                    <button
                                        type="button"
                                        className="file-remove-btn"
                                        onClick={() => eliminarArchivo(index)}
                                        aria-label={`Eliminar archivo ${file.name}`}
                                        title="Eliminar archivo"
                                    >
                                        &times;
                                    </button>
                                </div>
                            ))}
                        </div>
                    )}

                    <button
                        type="submit"
                        className="submit-btn"
                        disabled={creandoTicket}
                        aria-busy={creandoTicket}
                    >
                        {creandoTicket ? (
                            <>
                                <span className="loading-spinner" aria-hidden="true" />
                                Creando ticket...
                            </>
                        ) : (
                            "Crear Ticket"
                        )}
                    </button>

                    </fieldset>
                </form>

            </div>

        </div>
    );
}