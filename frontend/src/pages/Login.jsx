import { useState } from 'react'
import axios from 'axios'
import { useNavigate } from 'react-router-dom'

const API = '/api'

const PAYS = [
  { code: '+216', label: '🇹🇳 +216' },
  { code: '+213', label: '🇩🇿 +213' },
  { code: '+212', label: '🇲🇦 +212' },
  { code: '+33',  label: '🇫🇷 +33'  },
  { code: '+32',  label: '🇧🇪 +32'  },
  { code: '+41',  label: '🇨🇭 +41'  },
  { code: '+1',   label: '🇺🇸 +1'   },
  { code: '+44',  label: '🇬🇧 +44'  },
  { code: '+49',  label: '🇩🇪 +49'  },
  { code: '+34',  label: '🇪🇸 +34'  },
  { code: '+39',  label: '🇮🇹 +39'  },
  { code: '+20',  label: '🇪🇬 +20'  },
  { code: '+218', label: '🇱🇾 +218' },
  { code: '+966', label: '🇸🇦 +966' },
  { code: '+971', label: '🇦🇪 +971' },
  { code: '+974', label: '🇶🇦 +974' },
]

export default function Login() {
  const [mode, setMode] = useState('connexion')
  const [form, setForm] = useState({ email: '', mot_de_passe: '', nom: '', prenom: '', telephone: '' })
  const [indicatif, setIndicatif] = useState('+216')
  const [erreur, setErreur] = useState('')
  const navigate = useNavigate()
  const handleChange = e => setForm({ ...form, [e.target.name]: e.target.value })

  const handleSubmit = async () => {
    setErreur('')
    try {
      if (mode === 'connexion') {
        const params = new URLSearchParams()
        params.append('username', form.email)
        params.append('password', form.mot_de_passe)
        const res = await axios.post(`${API}/auth/connexion`, params)
        localStorage.setItem('token', res.data.access_token)
        localStorage.setItem('role', res.data.role)
        if (res.data.role === 'admin') {
          window.location.replace('/dashboard')
        } else {
          window.location.replace('/tracking')
        }
      } else {
        const telephoneComplet = form.telephone ? `${indicatif}${form.telephone}` : ''
        const res = await axios.post(`${API}/auth/inscription`, {
          ...form,
          telephone: telephoneComplet
        })
        localStorage.setItem('token', res.data.access_token)
        localStorage.setItem('role', 'passager')
        window.location.replace('/checkin')
      }
    } catch (e) {
      setErreur(e.response?.data?.detail || 'Erreur de connexion')
    }
  }

  return (
    <div style={styles.container}>
      <div style={styles.card}>
        <h1 style={styles.title}>🧳 BagTrack</h1>
        <p style={styles.subtitle}>Suivi de bagages en temps réel</p>

        <div style={styles.tabs}>
          <button style={mode === 'connexion' ? styles.tabActive : styles.tab}
            onClick={() => setMode('connexion')}>Connexion</button>
          <button style={mode === 'inscription' ? styles.tabActive : styles.tab}
            onClick={() => setMode('inscription')}>Inscription</button>
        </div>

        {mode === 'inscription' && <>
          <input style={styles.input} name="nom" placeholder="Nom" onChange={handleChange} />
          <input style={styles.input} name="prenom" placeholder="Prénom" onChange={handleChange} />

          {}
          <div style={styles.phoneRow}>
            <select
              style={styles.selectPays}
              value={indicatif}
              onChange={e => setIndicatif(e.target.value)}
            >
              {PAYS.map(p => (
                <option key={p.code} value={p.code}>{p.label}</option>
              ))}
            </select>
            <input
              style={styles.phoneInput}
              name="telephone"
              placeholder="XX XXX XXX"
              onChange={handleChange}
              type="tel"
            />
          </div>
        </>}

        <input style={styles.input} name="email" placeholder="Email" onChange={handleChange} />
        <input style={styles.input} name="mot_de_passe" placeholder="Mot de passe"
          type="password" onChange={handleChange} />

        {erreur && <p style={styles.erreur}>{erreur}</p>}

        <button style={styles.btn} onClick={handleSubmit}>
          {mode === 'connexion' ? 'Se connecter' : "S'inscrire"}
        </button>
      </div>
    </div>
  )
}

const styles = {
  container: { minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#f0f4f8' },
  card: { background: 'white', padding: '2rem', borderRadius: '12px', boxShadow: '0 4px 20px rgba(0,0,0,0.1)', width: '100%', maxWidth: '400px' },
  title: { textAlign: 'center', fontSize: '2rem', margin: '0 0 0.25rem' },
  subtitle: { textAlign: 'center', color: '#666', marginBottom: '1.5rem' },
  tabs: { display: 'flex', marginBottom: '1.5rem', borderRadius: '8px', overflow: 'hidden', border: '1px solid #e0e0e0' },
  tab: { flex: 1, padding: '0.75rem', border: 'none', background: 'white', cursor: 'pointer', color: '#666' },
  tabActive: { flex: 1, padding: '0.75rem', border: 'none', background: '#2563eb', cursor: 'pointer', color: 'white', fontWeight: 'bold' },
  input: { width: '100%', padding: '0.75rem', marginBottom: '1rem', borderRadius: '8px', border: '1px solid #e0e0e0', fontSize: '1rem', boxSizing: 'border-box' },
  phoneRow: { display: 'flex', gap: '0.5rem', marginBottom: '1rem' },
  selectPays: { padding: '0.75rem 0.5rem', borderRadius: '8px', border: '1px solid #e0e0e0', fontSize: '0.95rem', background: 'white', cursor: 'pointer', flexShrink: 0 },
  phoneInput: { flex: 1, padding: '0.75rem', borderRadius: '8px', border: '1px solid #e0e0e0', fontSize: '1rem', boxSizing: 'border-box' },
  btn: { width: '100%', padding: '0.875rem', background: '#2563eb', color: 'white', border: 'none', borderRadius: '8px', fontSize: '1rem', fontWeight: 'bold', cursor: 'pointer' },
  erreur: { color: '#dc2626', marginBottom: '1rem', textAlign: 'center' }
}