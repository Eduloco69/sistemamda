import { io } from "socket.io-client"

const socket = io(

  import.meta.env.VITE_API_URL,

  {
    withCredentials: true,
    autoConnect: false,
    auth: {
      apiKey: import.meta.env.VITE_API_KEY
    }
  }
)

export default socket
