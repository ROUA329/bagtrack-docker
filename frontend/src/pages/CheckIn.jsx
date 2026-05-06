import { useState, useEffect, useRef } from 'react'
import axios from 'axios'
import { useNavigate } from 'react-router-dom'
import { Html5Qrcode } from 'html5-qrcode'

const API = '/api'
const API_PHOTOS = '/api'
const METHODES = [
  {
    id: 'code_barre',
    label: 'Code à barres',
    icon: '📊',
    fiabilite: 'Très fiable (99%)',
    couleur: '#16a34a',
    bg: '#dcfce7',
    description: 'Scan automatique du code barre imprimé sur le bagage'
  },
  {
    id: 'visuel',
    label: 'Reconnaissance visuelle',
    icon: '🖼️',
    fiabilite: 'Fiable (70-90%)',
    couleur: '#d97706',
    bg: '#fef3c7',
    description: 'Identification par couleur et forme du bagage'
  },
  {
    id: 'rfid',
    label: 'RFID',
    icon: '📡',
    fiabilite: 'Très fiable (99.9%)',
    couleur: '#7c3aed',
    bg: '#ede9fe',
    description: 'Identification par puce RFID intégrée au bagage (matériel requis)'
  }
]
export default function CheckIn() {
  const [chargement, setChargement] = useState(false)
  const [vols, setVols] = useState([])
  const [form, setForm] = useState({ code_barre: '', id_vol: '' })
  const [message, setMessage] = useState('')
  const [erreur, setErreur] = useState('')
  const [scanning, setScanning] = useState(false)
  const [photos, setPhotos] = useState([])
  const [previews, setPreviews] = useState([])
  const [methode, setMethode] = useState('code_barre')
  const scannerRef = useRef(null)
  const navigate = useNavigate()
  const token = localStorage.getItem('token')

  const methodeActive = METHODES.find(m => m.id === methode)

  useEffect(() => {
    axios.get(`${API}/bagages/vols`, {
      headers: { 'ngrok-skip-browser-warning': 'true' }
    }).then(r => setVols(r.data))
  }, [])

  useEffect(() => {
    return () => {
      if (scannerRef.current) {
        scannerRef.current.stop().catch(() => {})
      }
    }
  }, [])

  const demarrerScan = async () => {
    setScanning(true)
    setErreur('')
    setTimeout(async () => {
      try {
        const scanner = new Html5Qrcode('reader')
        scannerRef.current = scanner
        await scanner.start(
          { facingMode: 'environment' },
          { fps: 10, qrbox: { width: 250, height: 150 } },
          (decodedText) => {
            setForm(prev => ({ ...prev, code_barre: decodedText }))
            scanner.stop().then(() => setScanning(false))
          },
          () => {}
        )
      } catch (e) {
        setErreur("Impossible d'accéder à la caméra")
        setScanning(false)
      }
    }, 100)
  }

  const arreterScan = async () => {
    if (scannerRef.current) {
      await scannerRef.current.stop().catch(() => {})
      scannerRef.current = null
    }
    setScanning(false)
  }

  const handleChange = e => setForm({ ...form, [e.target.name]: e.target.value })

  const handlePhotos = e => {
    const fichiers = Array.from(e.target.files)
    if (fichiers.length === 0) return
    setPhotos(prev => [...prev, ...fichiers])
    fichiers.forEach(f => {
      const reader = new FileReader()
      reader.onload = ev => setPreviews(p => [...p, ev.target.result])
      reader.readAsDataURL(f)
    })
  }
  const compresserPhoto = (file) => {
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      const img = new Image()
      img.onload = () => {
        const canvas = document.createElement('canvas')
        const MAX = 800
        let w = img.width, h = img.height
        if (w > MAX) { h = h * MAX / w; w = MAX }
        if (h > MAX) { w = w * MAX / h; h = MAX }
        canvas.width = w
        canvas.height = h
        canvas.getContext('2d').drawImage(img, 0, 0, w, h)
        canvas.toBlob(resolve, 'image/jpeg', 0.7)
      }
      img.src = e.target.result
    }
    reader.readAsDataURL(file)
  })
}

  const supprimerPhoto = (index) => {
    setPhotos(prev => prev.filter((_, i) => i !== index))
    setPreviews(prev => prev.filter((_, i) => i !== index))
  }

  const handleSubmit = async () => {
    setMessage(''); setErreur('')
    if (!form.code_barre && methode === 'code_barre') {
      setErreur('Scanne ou entre un code à barres'); return
    }
    if (!form.id_vol) { setErreur('Sélectionne un vol'); return }
    if (methode === 'visuel' && photos.length === 0) {
      setErreur('Ajoute au moins une photo du bagage'); return
    }

    setChargement(true)

    const headersJson = {
      Authorization: `Bearer ${token}`,
      'ngrok-skip-browser-warning': 'true'
    }

    try {
      const code = form.code_barre || `VIS-${Date.now()}`

      const res = await axios.post(
        `${API}/bagages/enregistrer`,
        { ...form, code_barre: code, id_vol: parseInt(form.id_vol) },
        { headers: headersJson }
      )

      console.log("✅ Bagage créé:", res.data.id)

      if (photos.length > 0) {
        console.log("📸 Envoi de", photos.length, "photos pour bagage", res.data.id)
        
        const formData = new FormData()
        const photosCompressees = await Promise.all(photos.map(compresserPhoto))
photosCompressees.forEach((p, i) => {
  formData.append('fichiers', new File([p], `photo_${i}.jpg`, { type: 'image/jpeg' }))
})
        try {
          const photoRes = await axios.post(
  `${API_PHOTOS}/bagages/photos/${res.data.id}`,
  formData,
  {
    headers: {
      Authorization: `Bearer ${token}`,
      'ngrok-skip-browser-warning': 'true'
    },
    timeout: 120000
  }
)
          console.log("✅ Photos uploadées:", photoRes.data)
        } catch (photoErr) {
  const status = photoErr.response?.status
  const detail = photoErr.response?.data?.detail
  const msg = photoErr.message
  setErreur(`❌ Erreur ${status || ''}: ${detail || msg}`)
  setChargement(false)
  return
}
      }

      setMessage('✅ Bagage enregistré avec succès !')
      setForm({ code_barre: '', id_vol: '' })
      setPhotos([])
      setPreviews([])
      setTimeout(() => window.location.replace('/tracking'), 1500)
    } catch (e) {
      setErreur(e.response?.data?.detail || "Erreur lors de l'enregistrement")
      setChargement(false)
    }
  }

  return (
    <div style={styles.container}>
      <div style={styles.card}>
        <h2 style={styles.title}>🧳 Enregistrement du bagage</h2>

        <label style={styles.label}>Code à barres</label>
        <div style={styles.scanRow}>
          <input
            style={{ ...styles.input, flex: 1, marginBottom: 0 }}
            name="code_barre"
            placeholder="Ex: BAG123456"
            value={form.code_barre}
            onChange={handleChange}
          />
          <button style={styles.btnScan} onClick={scanning ? arreterScan : demarrerScan}>
            {scanning ? '⏹ Stop' : '📷 Scanner'}
          </button>
        </div>

        {scanning && (
          <div style={styles.scannerBox}>
            <div id="reader" style={{ width: '100%' }} />
            <p style={styles.scanHint}>Place le code à barres dans le cadre</p>
          </div>
        )}

        {form.code_barre && !scanning && (
          <p style={styles.codeDetecte}>✅ Code détecté : <strong>{form.code_barre}</strong></p>
        )}

        <label style={styles.label}>Vol</label>
        <select style={styles.input} name="id_vol" value={form.id_vol} onChange={handleChange}>
          <option value="">-- Sélectionne ton vol --</option>
          {vols.map(v => (
            <option key={v.id} value={v.id}>
              {v.numero_vol} — {v.aeroport_depart} → {v.aeroport_arrivee}
            </option>
          ))}
        </select>

        <label style={styles.label}>Moyens de détection</label>
        <div style={styles.methodesGrid}>
          {METHODES.map(m => (
            <button
              key={m.id}
              style={{
                ...styles.methodeBtn,
                border: methode === m.id ? '2px solid #2563eb' : '2px solid #e5e7eb',
                background: methode === m.id ? '#eff6ff' : 'white',
              }}
              onClick={() => setMethode(m.id)}
            >
              <span style={styles.methodeIcon}>{m.icon}</span>
              <span style={styles.methodeLabel}>{m.label}</span>
            </button>
          ))}
        </div>

        <div style={{
          ...styles.fiabiliteBadge,
          background: methodeActive.bg,
          color: methodeActive.couleur,
          border: `1px solid ${methodeActive.couleur}`
        }}>
          🎯 Fiabilité de détection : <strong>{methodeActive.fiabilite}</strong>
        </div>

        <p style={styles.methodeDesc}>{methodeActive.description}</p>

        <label style={styles.label}>Photos du bagage</label>
        <div style={styles.photosGrid}>
          {previews.map((src, i) => (
            <div key={i} style={styles.previewBox}>
              <img src={src} alt={`photo ${i+1}`} style={styles.previewImg} />
              <button style={styles.btnSupprimer} onClick={() => supprimerPhoto(i)}>✕</button>
              <span style={styles.angleLabel}>
                {['face','dos','côté G','côté D','dessus','dessous'][i] || `photo ${i+1}`}
              </span>
            </div>
          ))}
          {previews.length < 6 && (
            <label style={styles.btnAjouterPhoto}>
              <span style={{ fontSize: '1.5rem' }}>📷</span>
              <span style={{ fontSize: '0.8rem', marginTop: '0.25rem' }}>+ Ajouter</span>
              <input
                type="file"
                accept="image/*"
                multiple
                style={{ display: 'none' }}
                onChange={handlePhotos}
              />
            </label>
          )}
        </div>

        {photos.length > 0 && (
          <p style={styles.codeDetecte}>
            ✅ {photos.length} photo(s) — angles : {
              ['face','dos','côté G','côté D','dessus','dessous']
                .slice(0, photos.length).join(', ')
            }
          </p>
        )}

        {message && <p style={styles.success}>{message}</p>}
        {erreur && <p style={styles.erreur}>{erreur}</p>}

        <button
          style={{ ...styles.btn, opacity: chargement ? 0.6 : 1 }}
          onClick={handleSubmit}
          disabled={chargement}
        >
          {chargement ? 'Enregistrement...' : 'Enregistrer le bagage'}
        </button>
        <button style={styles.btnSecondaire} onClick={() => navigate('/tracking')}>
          Voir mes bagages →
        </button>
      </div>
    </div>
  )
}

const styles = {
  container: { minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#f0f4f8', padding: '1rem' },
  card: { background: 'white', padding: '2rem', borderRadius: '12px', boxShadow: '0 4px 20px rgba(0,0,0,0.1)', width: '100%', maxWidth: '440px' },
  title: { textAlign: 'center', marginBottom: '1.5rem' },
  label: { display: 'block', marginBottom: '0.25rem', fontWeight: '600', color: '#374151', marginTop: '1rem' },
  input: { width: '100%', padding: '0.75rem', marginBottom: '1rem', borderRadius: '8px', border: '1px solid #e0e0e0', fontSize: '1rem', boxSizing: 'border-box' },
  scanRow: { display: 'flex', gap: '0.5rem', alignItems: 'center', marginBottom: '1rem' },
  btnScan: { padding: '0.75rem 1rem', background: '#f0f4f8', border: '1px solid #e0e0e0', borderRadius: '8px', cursor: 'pointer', whiteSpace: 'nowrap', fontSize: '0.9rem' },
  scannerBox: { marginBottom: '1rem', borderRadius: '8px', overflow: 'hidden', border: '2px solid #2563eb' },
  scanHint: { textAlign: 'center', color: '#6b7280', fontSize: '0.85rem', margin: '0.5rem 0' },
  codeDetecte: { color: '#16a34a', fontSize: '0.875rem', marginBottom: '1rem' },
  methodesGrid: { display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem', marginBottom: '0.75rem' },
  methodeBtn: { padding: '0.75rem 0.25rem', borderRadius: '10px', cursor: 'pointer', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.3rem', transition: 'all 0.2s' },
  methodeIcon: { fontSize: '1.4rem' },
  methodeLabel: { fontSize: '0.72rem', fontWeight: '600', color: '#374151', textAlign: 'center', lineHeight: 1.2 },
  fiabiliteBadge: { padding: '0.6rem 1rem', borderRadius: '8px', fontSize: '0.85rem', marginBottom: '0.5rem', textAlign: 'center' },
  methodeDesc: { color: '#6b7280', fontSize: '0.8rem', textAlign: 'center', marginBottom: '1rem' },
  photosGrid: { display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '1rem' },
  previewBox: { position: 'relative', width: '80px' },
  previewImg: { width: '80px', height: '80px', objectFit: 'cover', borderRadius: '8px', border: '1px solid #e0e0e0' },
  btnSupprimer: { position: 'absolute', top: '-6px', right: '-6px', background: '#dc2626', color: 'white', border: 'none', borderRadius: '50%', width: '20px', height: '20px', fontSize: '0.7rem', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center' },
  angleLabel: { display: 'block', fontSize: '0.65rem', color: '#6b7280', textAlign: 'center', marginTop: '2px' },
  btnAjouterPhoto: { width: '80px', height: '80px', border: '2px dashed #2563eb', borderRadius: '8px', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', color: '#2563eb', background: '#eff6ff' },
  btn: { width: '100%', padding: '0.875rem', background: '#2563eb', color: 'white', border: 'none', borderRadius: '8px', fontSize: '1rem', fontWeight: 'bold', cursor: 'pointer', marginBottom: '0.75rem', marginTop: '1rem' },
  btnSecondaire: { width: '100%', padding: '0.75rem', background: 'transparent', color: '#2563eb', border: '1px solid #2563eb', borderRadius: '8px', fontSize: '1rem', cursor: 'pointer' },
  success: { color: '#16a34a', textAlign: 'center', marginBottom: '1rem' },
  erreur: { color: '#dc2626', textAlign: 'center', marginBottom: '1rem' }
}