
import { Bell, User } from "lucide-react"
import useAuth from "../../hooks/useAuth"
import "../../styles/Dashboard.css"

export default function Topbar({ email }) {
  const { logout } = useAuth()

  return (
    <header className="topbar">
      <div className="topbar-logo">
        <img
          src="logo.png"
          alt="AsomedUC"
          className="company-logo"
        />
      </div>

      <div className="user-box">
        <Bell size={20} />

        <div className="user-info">
          <User size={20} />
          <span>{email}</span>
        </div>

        <button
          className="logout-btn"
          onClick={logout}
        >
          Salir
        </button>
      </div>
    </header>
  )
}