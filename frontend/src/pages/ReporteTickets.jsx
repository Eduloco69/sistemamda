
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  Download,
  FileSpreadsheet,
  RotateCcw,
} from "lucide-react";

import api from "../services/api";
import "../styles/ReporteTickets.css";

const ESTADOS = [
  { id: 1, nombre: "Abierto" },
  { id: 2, nombre: "Anulado" },
  { id: 3, nombre: "Asignado" },
  { id: 4, nombre: "En Gestión" },
  { id: 5, nombre: "Derivado" },
  { id: 6, nombre: "Resuelto" },
  { id: 7, nombre: "Reabierto" },
  { id: 8, nombre: "Cerrado" },
];

const PRIORIDADES = [
  { id: 1, nombre: "Baja" },
  { id: 2, nombre: "Media" },
  { id: 3, nombre: "Alta" },
  { id: 4, nombre: "Crítica" },
];

function obtenerNombreArchivo(response) {
  const header = response?.headers?.["content-disposition"];
  const match = header?.match(
    /filename\*?=(?:UTF-8''|")?([^";]+)/i
  );

  if (match?.[1]) {
    try {
      return decodeURIComponent(
        match[1].replaceAll('"', "").trim()
      );
    } catch {
      return match[1].replaceAll('"', "").trim();
    }
  }

  return `reporte_tickets_${new Date()
    .toISOString()
    .slice(0, 10)}.xlsx`;
}

export default function ReporteTickets() {
  const navigate = useNavigate();

  const [filtros, setFiltros] = useState({
    estadoId: "",
    prioridadId: "",
    asignadoId: "",
    categoriaId: "",
    subcategoriaId: "",
    fechaDesde: "",
    fechaHasta: "",
  });

  const [tecnicos, setTecnicos] = useState([]);
  const [categorias, setCategorias] = useState([]);
  const [subcategorias, setSubcategorias] = useState([]);

  const [cargandoCatalogos, setCargandoCatalogos] = useState(true);
  const [cargandoSubcategorias, setCargandoSubcategorias] =
    useState(false);
  const [descargando, setDescargando] = useState(false);

  const [error, setError] = useState("");

  // Cargar técnicos y categorías
  useEffect(() => {
    let activo = true;

    async function cargarCatalogos() {
      setCargandoCatalogos(true);

      const resultados = await Promise.allSettled([
        api.get("/ticket/tecnico"),
        api.get("/categoria"),
      ]);

      if (!activo) return;

      const [respuestaTecnicos, respuestaCategorias] = resultados;

      if (respuestaTecnicos.status === "fulfilled") {
        setTecnicos(
          respuestaTecnicos.value.data?.Tecnicos ?? []
        );
      } else {
        setError("No fue posible cargar la lista de técnicos.");
      }

      if (respuestaCategorias.status === "fulfilled") {
        setCategorias(
          respuestaCategorias.value.data?.Categorias ?? []
        );
      } else {
        setError((prev) =>
          prev
            ? `${prev} Tampoco fue posible cargar las categorías.`
            : "No fue posible cargar las categorías."
        );
      }

      setCargandoCatalogos(false);
    }

    cargarCatalogos();

    return () => {
      activo = false;
    };
  }, []);

  // Cargar subcategorías según la categoría seleccionada
  useEffect(() => {
    let activo = true;

    async function cargarSubcategorias() {
      if (!filtros.categoriaId) {
        setSubcategorias([]);
        setCargandoSubcategorias(false);
        return;
      }

      setSubcategorias([]);
      setCargandoSubcategorias(true);

      try {
        const response = await api.get(
          `/categoria/subcategoria/${filtros.categoriaId}`
        );

        if (activo) {
          setSubcategorias(
            response.data?.Subcategorias ?? []
          );
        }
      } catch (error) {
        if (activo) {
          setSubcategorias([]);
          setError(
            error?.response?.data?.Mensaje ||
              "No fue posible cargar las subcategorías."
          );
        }
      } finally {
        if (activo) {
          setCargandoSubcategorias(false);
        }
      }
    }

    cargarSubcategorias();

    return () => {
      activo = false;
    };
  }, [filtros.categoriaId]);

  // Subcategorías válidas
  const subcategoriasDisponibles = useMemo(
    () =>
      subcategorias.filter(
        (item) => item.subCatId != null
      ),
    [subcategorias]
  );

  // Actualizar filtros
  function cambiarFiltro(nombre, valor) {
    setFiltros((actual) => ({
      ...actual,
      [nombre]: valor,
      ...(nombre === "categoriaId"
        ? { subcategoriaId: "" }
        : {}),
    }));

    setError("");
  }

  // Limpiar filtros
  function limpiarFiltros() {
    setFiltros({
      estadoId: "",
      prioridadId: "",
      asignadoId: "",
      categoriaId: "",
      subcategoriaId: "",
      fechaDesde: "",
      fechaHasta: "",
    });

    setSubcategorias([]);
    setError("");
  }

  // Generar y descargar reporte
  async function generarReporte(event) {
    event.preventDefault();
    setError("");

    if (
      filtros.fechaDesde &&
      filtros.fechaHasta &&
      filtros.fechaDesde > filtros.fechaHasta
    ) {
      setError(
        "La fecha desde no puede ser posterior a la fecha hasta."
      );
      return;
    }

    // Convertir los identificadores a números
    const params = {};

    Object.entries(filtros).forEach(([key, value]) => {
      if (value !== "") {
        params[key] = [
          "estadoId",
          "prioridadId",
          "asignadoId",
          "categoriaId",
          "subcategoriaId",
        ].includes(key)
          ? Number(value)
          : value;
      }
    });

    setDescargando(true);

    try {
      const response = await api.get("/ticket/exportar", {
        params,
        responseType: "blob",
      });

      const blob = new Blob([response.data], {
        type:
          response.headers?.["content-type"] ||
          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      });

      const url = window.URL.createObjectURL(blob);
      const enlace = document.createElement("a");

      enlace.href = url;
      enlace.download = obtenerNombreArchivo(response);

      document.body.appendChild(enlace);
      enlace.click();
      enlace.remove();

      window.URL.revokeObjectURL(url);
    } catch (err) {
      let mensaje =
        "No fue posible generar el reporte. Inténtalo nuevamente.";

      if (err?.response?.data instanceof Blob) {
        try {
          const contenido = await err.response.data.text();
          const json = JSON.parse(contenido);

          mensaje =
            json?.Mensaje ||
            json?.mensaje ||
            mensaje;
        } catch {
          // Se mantiene el mensaje genérico.
        }
      } else {
        mensaje =
          err?.response?.data?.Mensaje ||
          err?.response?.data?.mensaje ||
          mensaje;
      }

      setError(mensaje);
    } finally {
      setDescargando(false);
    }
  }

  return (
    <div className="reporte-tickets-page">
      <div className="reporte-tickets-header">
        <button
          type="button"
          className="reporte-volver"
          onClick={() => navigate("/reportes")}
        >
          <ArrowLeft size={18} />
          Volver a reportes
        </button>

        <div>
          <h1>Reporte de tickets</h1>
          <p>
            Selecciona los filtros que deseas aplicar para
            generar y descargar el reporte.
          </p>
        </div>
      </div>

      <form
        className="reporte-filtros-card"
        onSubmit={generarReporte}
      >
        <div className="reporte-card-heading">
          <div className="reporte-card-icon">
            <FileSpreadsheet size={22} />
          </div>

          <div>
            <h2>Filtros del reporte</h2>
            <p>Todos los filtros son opcionales.</p>
          </div>
        </div>

        {error && (
          <div className="reporte-alerta" role="alert">
            {error}
          </div>
        )}

        {cargandoCatalogos && (
          <p className="reporte-cargando">
            Cargando técnicos y categorías...
          </p>
        )}

        <div className="reporte-filtros-grid">
          {/* Estado */}
          <div className="reporte-campo">
            <label htmlFor="estadoId">
              Estado del ticket
            </label>

            <select
              id="estadoId"
              value={filtros.estadoId}
              onChange={(e) =>
                cambiarFiltro("estadoId", e.target.value)
              }
            >
              <option value="">Todos los estados</option>

              {ESTADOS.map((estado) => (
                <option key={estado.id} value={estado.id}>
                  {estado.nombre}
                </option>
              ))}
            </select>
          </div>

          {/* Prioridad */}
          <div className="reporte-campo">
            <label htmlFor="prioridadId">
              Prioridad
            </label>

            <select
              id="prioridadId"
              value={filtros.prioridadId}
              onChange={(e) =>
                cambiarFiltro("prioridadId", e.target.value)
              }
            >
              <option value="">
                Todas las prioridades
              </option>

              {PRIORIDADES.map((prioridad) => (
                <option
                  key={prioridad.id}
                  value={prioridad.id}
                >
                  {prioridad.nombre}
                </option>
              ))}
            </select>
          </div>

          {/* Técnico */}
          <div className="reporte-campo">
            <label htmlFor="asignadoId">
              Técnico asignado
            </label>

            <select
              id="asignadoId"
              value={filtros.asignadoId}
              onChange={(e) =>
                cambiarFiltro("asignadoId", e.target.value)
              }
            >
              <option value="">Todos los técnicos</option>

              {tecnicos.map((tecnico) => (
                <option
                  key={tecnico.userId}
                  value={tecnico.userId}
                >
                  {tecnico.Nombre}
                </option>
              ))}
            </select>
          </div>

          {/* Categoría */}
          <div className="reporte-campo">
            <label htmlFor="categoriaId">
              Categoría
            </label>

            <select
              id="categoriaId"
              value={filtros.categoriaId}
              onChange={(e) =>
                cambiarFiltro("categoriaId", e.target.value)
              }
            >
              <option value="">
                Todas las categorías
              </option>

              {categorias.map((categoria) => (
                <option
                  key={categoria.categoriaId}
                  value={categoria.categoriaId}
                >
                  {categoria.categoria}
                </option>
              ))}
            </select>
          </div>

          {/* Subcategoría */}
          <div className="reporte-campo">
            <label htmlFor="subcategoriaId">
              Subcategoría
            </label>

            <select
              id="subcategoriaId"
              value={filtros.subcategoriaId}
              onChange={(e) =>
                cambiarFiltro("subcategoriaId", e.target.value)
              }
              disabled={
                !filtros.categoriaId ||
                cargandoSubcategorias
              }
            >
              <option value="">
                {!filtros.categoriaId
                  ? "Primero selecciona una categoría"
                  : cargandoSubcategorias
                    ? "Cargando subcategorías..."
                    : "Todas las subcategorías"}
              </option>

              {subcategoriasDisponibles.map(
                (subcategoria) => (
                  <option
                    key={subcategoria.subCatId}
                    value={subcategoria.subCatId}
                  >
                    {subcategoria.subCat}
                  </option>
                )
              )}
            </select>
          </div>

          {/* Fecha desde */}
          <div className="reporte-campo">
            <label htmlFor="fechaDesde">
              Fecha desde
            </label>

            <input
              id="fechaDesde"
              type="date"
              value={filtros.fechaDesde}
              max={filtros.fechaHasta || undefined}
              onChange={(e) =>
                cambiarFiltro("fechaDesde", e.target.value)
              }
            />
          </div>

          {/* Fecha hasta */}
          <div className="reporte-campo">
            <label htmlFor="fechaHasta">
              Fecha hasta
            </label>

            <input
              id="fechaHasta"
              type="date"
              value={filtros.fechaHasta}
              min={filtros.fechaDesde || undefined}
              onChange={(e) =>
                cambiarFiltro("fechaHasta", e.target.value)
              }
            />
          </div>
        </div>

        <div className="reporte-filtros-footer">
          <button
            type="button"
            className="reporte-btn-secundario"
            onClick={limpiarFiltros}
            disabled={descargando}
          >
            <RotateCcw size={17} />
            Limpiar filtros
          </button>

          <button
            type="submit"
            className="reporte-btn-principal"
            disabled={descargando || cargandoCatalogos}
          >
            <Download size={18} />

            {descargando
              ? "Generando reporte..."
              : "Generar y descargar"}
          </button>
        </div>
      </form>
    </div>
  );
}
