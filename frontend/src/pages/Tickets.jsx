import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import api from "../services/api";
import useAuth from "../hooks/useAuth";
import "../styles/Tickets.css";

export default function Tickets() {
  const navigate = useNavigate();
  const { hasPermission } = useAuth();

  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pagina, setPagina] = useState(1);
  const [totalPaginas, setTotalPaginas] = useState(1);
  const [categorias, setCategorias] = useState([]);
  const [subcategorias, setSubcategorias] = useState([]);

  const [filters, setFilters] = useState({
    estado: "",
    asignado: "",
    categoria: "",
    subcategoria: "",
    prioridad: "",
    nroTicket: "",
    fechaDesde: "",
    fechaHasta: "",
  });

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

  async function fetchTickets(filtrosActuales = filters, paginaActual = pagina) {
    try {
      setLoading(true);

      const response = await api.get("/ticket", {
        params: {
          ...filtrosActuales,
          pagina: paginaActual,
        },
      });

      setTickets(response.data.tickets || []);
      setTotalPaginas(response.data.total_paginas || 1);
    } catch (error) {
      console.error("Error cargando tickets:", error);
      setTickets([]);
      setTotalPaginas(1);
    } finally {
      setLoading(false);
    }
  }

  async function fetchCategorias() {
    try {
      const response = await api.get("/categoria");

      const categoriasActivas = (
        response.data.Categorias || []
      ).filter((categoria) => {
        if (categoria.activo !== true) {
          return false;
        }

        if (!esAdmin && categoria.adminflg === true) {
          return false;
        }

        return true;
      });

      setCategorias(categoriasActivas);
    } catch (error) {
      console.error("Error cargando categorías:", error);
    }
  }

  async function fetchSubcategorias(categoriaId) {
    if (!categoriaId) {
      setSubcategorias([]);
      return;
    }

    try {
      const response = await api.get(
        `/categoria/subcategoria/${categoriaId}`
      );

      const subcategoriasActivas = (
        response.data.Subcategorias || []
      ).filter((subcategoria) => {
        if (subcategoria.activo !== true) {
          return false;
        }

        if (!esAdmin && subcategoria.adminflg === true) {
          return false;
        }

        return true;
      });

      setSubcategorias(subcategoriasActivas);
    } catch (error) {
      console.error("Error cargando subcategorías:", error);
      setSubcategorias([]);
    }
  }

  useEffect(() => {
    fetchCategorias();
  }, []);

  useEffect(() => {
    fetchTickets(filters, pagina);
  }, [pagina]);

  function handleChange(e) {
    const { name, value } = e.target;

    const nuevosFiltros = {
      ...filters,
      [name]: value,
      ...(name === "categoria" ? { subcategoria: "" } : {}),
    };

    setFilters(nuevosFiltros);

    if (name === "categoria") {
      fetchSubcategorias(value);
    }
  }

  function handleSearch() {
    setPagina(1);
    fetchTickets(filters, 1);
  }

  function handleClearFilters() {
    const filtrosVacios = {
      estado: "",
      asignado: "",
      categoria: "",
      subcategoria: "",
      prioridad: "",
      nroTicket: "",
      fechaDesde: "",
      fechaHasta: "",
    };

    setFilters(filtrosVacios);
    setSubcategorias([]);
    setPagina(1);
    fetchTickets(filtrosVacios, 1);
  }

  function formatDate(date) {
    if (!date) return "—";

    const parsedDate = new Date(date);

    if (Number.isNaN(parsedDate.getTime())) {
      return "—";
    }

    return parsedDate.toLocaleDateString("es-CL", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
  }

  function getVisiblePages() {
    if (totalPaginas <= 0) return [];

    const group = Math.floor((pagina - 1) / 10);
    const start = group * 10 + 1;
    const end = Math.min(start + 9, totalPaginas);

    return Array.from(
      { length: end - start + 1 },
      (_, i) => start + i
    );
  }

  function abrirTicket(ticketId) {
    navigate(`/tickets/${ticketId}`);
  }

  if (!modo) {
    return (
      <div className="tickets-page">
        <div className="tickets-empty">
          No tienes permisos para consultar tickets.
        </div>
      </div>
    );
  }

  return (
    <div className="tickets-page">
      <h1>Tickets</h1>

      <div className="ticket-filters">
        <input
          name="nroTicket"
          placeholder="N.º de ticket"
          value={filters.nroTicket}
          onChange={handleChange}
          aria-label="Número de ticket"
        />

        <select
          name="estado"
          value={filters.estado}
          onChange={handleChange}
          aria-label="Filtrar por estado"
        >
          <option value="">Todos los estados</option>
          <option value="1">Abierto</option>
          <option value="3">Asignado</option>
          <option value="4">En Gestión</option>
          <option value="5">Derivado</option>
          <option value="6">Resuelto</option>
          <option value="7">Reabierto</option>
          <option value="8">Cerrado</option>
          <option value="2">Anulado</option>
        </select>

        <input
          name="asignado"
          placeholder="Técnico asignado"
          value={filters.asignado}
          onChange={handleChange}
          aria-label="Filtrar por técnico asignado"
        />

        <select
          name="categoria"
          value={filters.categoria}
          onChange={handleChange}
          aria-label="Filtrar por categoría"
        >
          <option value="">Todas las categorías</option>

          {categorias.map((cat) => (
            <option key={cat.categoriaId} value={cat.categoriaId}>
              {cat.categoria}
            </option>
          ))}
        </select>

        <select
          name="subcategoria"
          value={filters.subcategoria}
          onChange={handleChange}
          disabled={!filters.categoria}
          aria-label="Filtrar por subcategoría"
        >
          <option value="">Todas las subcategorías</option>

          {subcategorias.map((sub) => (
            <option key={sub.subCatId} value={sub.subCatId}>
              {sub.subCat}
            </option>
          ))}
        </select>

        <select
          name="prioridad"
          value={filters.prioridad}
          onChange={handleChange}
          aria-label="Filtrar por prioridad"
        >
          <option value="">Todas las prioridades</option>
          <option value="Baja">Baja</option>
          <option value="Media">Media</option>
          <option value="Alta">Alta</option>
          <option value="Crítica">Crítica</option>
        </select>

        <label className="ticket-date-filter">
          <span>Desde</span>
          <input
            type="date"
            name="fechaDesde"
            value={filters.fechaDesde}
            onChange={handleChange}
            aria-label="Fecha desde"
          />
        </label>

        <label className="ticket-date-filter">
          <span>Hasta</span>
          <input
            type="date"
            name="fechaHasta"
            value={filters.fechaHasta}
            onChange={handleChange}
            aria-label="Fecha hasta"
          />
        </label>

        <div className="ticket-filter-actions">
          <button
            type="button"
            className="ticket-search-btn"
            onClick={handleSearch}
          >
            Buscar
          </button>

          <button
            type="button"
            className="ticket-clear-btn"
            onClick={handleClearFilters}
          >
            Limpiar
          </button>
        </div>
      </div>

      {loading ? (
        <div className="tickets-loading">Cargando tickets...</div>
      ) : tickets.length === 0 ? (
        <div className="tickets-empty">
          No se encontraron tickets con los filtros seleccionados.
        </div>
      ) : (
        <div className="tickets-grid">
          {tickets.map((ticket) => (
            <article
              key={ticket.ticketId}
              className="ticket-card"
              onClick={() => abrirTicket(ticket.ticketId)}
              role="button"
              tabIndex={0}
              aria-label={`Abrir ticket ${ticket.NroTicket}`}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  abrirTicket(ticket.ticketId);
                }
              }}
            >
              <div className="ticket-header">
                <span
                  className="ticket-category"
                  style={{
                    backgroundColor: ticket.color || "#25336D",
                  }}
                  title={ticket.categoria}
                >
                  {ticket.categoria || "Sin categoría"}
                </span>

                <span
                  className={`priority ${
                    ticket.prioridadTicket || ""
                  }`}
                >
                  {ticket.prioridadTicket || "Sin prioridad"}
                </span>
              </div>

              <h3 className="ticket-number">
                {ticket.NroTicket}
              </h3>

              <p className="ticket-title" title={ticket.tituloTicket}>
                {ticket.tituloTicket || "Sin título"}
              </p>

              <div className="ticket-people">
                <div className="ticket-person">
                  <span className="ticket-label">
                    Solicitante
                  </span>

                  <span
                    className="ticket-person-name"
                    title={ticket.usuarioSolicitante || "No registrado"}
                  >
                    {ticket.usuarioSolicitante || "No registrado"}
                  </span>
                </div>

                <div className="ticket-person">
                  <span className="ticket-label">
                    Asignado a
                  </span>

                  <span
                    className={`ticket-person-name ${
                      ticket.usuarioAsignado ? "" : "unassigned"
                    }`}
                    title={ticket.usuarioAsignado || "Sin asignación"}
                  >
                    {ticket.usuarioAsignado || "Sin asignación"}
                  </span>
                </div>
              </div>

              <div className="ticket-footer">
                <span
                  className={`status ${
                    {
                      1: "abierto",
                      2: "anulado",
                      3: "asignado",
                      4: "gestion",
                      5: "derivado",
                      6: "resuelto",
                      7: "reabierto",
                      8: "cerrado",
                    }[ticket.estadoTicketId] || "sin-estado"
                  }`}
                >
                  {ticket.estadoTicket || "Sin estado"}
                </span>

                <span className="ticket-date">
                  {formatDate(ticket.fechaCreacionTicket)}
                </span>
              </div>
            </article>
          ))}
        </div>
      )}

      {!loading && totalPaginas > 1 && (
        <div className="pagination">
          {pagina > 10 && (
            <button
              type="button"
              className="page-btn"
              onClick={() => setPagina(Math.max(1, pagina - 10))}
              aria-label="Páginas anteriores"
              title="Páginas anteriores"
            >
              ←
            </button>
          )}

          {getVisiblePages().map((num) => (
            <button
              type="button"
              key={num}
              className={
                pagina === num ? "page-btn active" : "page-btn"
              }
              onClick={() => setPagina(num)}
              aria-current={pagina === num ? "page" : undefined}
            >
              {num}
            </button>
          ))}

          {pagina <= totalPaginas - 10 && (
            <button
              type="button"
              className="page-btn"
              onClick={() =>
                setPagina(Math.min(totalPaginas, pagina + 10))
              }
              aria-label="Páginas siguientes"
              title="Páginas siguientes"
            >
              →
            </button>
          )}
        </div>
      )}
    </div>
  );
}