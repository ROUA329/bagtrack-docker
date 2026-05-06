import { Routes, Route, Navigate } from 'react-router-dom'
import Login from './pages/Login'
import CheckIn from './pages/CheckIn'
import Tracking from './pages/Tracking'
import Dashboard from './pages/Dashboard'

function ProtectedRoute({ children }) {
  const token = localStorage.getItem('token')
  if (!token) return <Navigate to="/login" replace />
  return children
}

function AdminRoute({ children }) {
  const token = localStorage.getItem('token')
  const role = localStorage.getItem('role')
  if (!token) return <Navigate to="/login" replace />
  if (role !== 'admin') return <Navigate to="/tracking" replace />
  return children
}

function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/tracking" replace />} />
      <Route path="/login" element={<Login />} />
      <Route path="/checkin" element={
        <ProtectedRoute><CheckIn /></ProtectedRoute>
      } />
      <Route path="/tracking" element={
        <ProtectedRoute><Tracking /></ProtectedRoute>
      } />
      <Route path="/dashboard" element={
        <AdminRoute><Dashboard /></AdminRoute>
      } />
    </Routes>
  )
}

export default App