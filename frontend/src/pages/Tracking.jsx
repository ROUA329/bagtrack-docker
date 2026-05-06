import { useState, useEffect, useRef, useCallback } from 'react'
import axios from 'axios'
import { useNavigate } from 'react-router-dom'

const API = '/api'
const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
const WS_URL = `${wsProtocol}//${window.location.host}`



function getToken() { return localStorage.getItem('token') }
function getRefreshToken() { return localStorage.getItem('refresh_token') }

function sauvegarderTokens(access, refresh) {
  localStorage.setItem('token', access)
  if (refresh) localStorage.setItem('refresh_token', refresh)
}

function tokenExpirerDans(secondes) {
  const token = getToken()
  if (!token) return true
  try {
    const payload = JSON.parse(atob(token.split('.')[1]))
    const expireAt = payload.exp * 1000
    return Date.now() > expireAt - secondes * 1000
  } catch { return true }
}

async function rafraichirToken() {
  const refresh = getRefreshToken()
  if (!refresh) return false
  try {
    const res = await axios.post(`${API}/auth/refresh`, { refresh_token: refresh })
    localStorage.setItem('token', res.data.access_token)
    return true
  } catch { return false }
}



export default function Tracking() {
  const [notifications, setNotifications] = useState([])
  const [bagages, setBagages] = useState([])
  const [anomalieModal, setAnomalieModal] = useState(null)
  const [anomalieType, setAnomalieType] = useState('identification_incorrecte')
  const [anomalieDesc, setAnomalieDesc] = useState('')
  const [anomalieEnvoi, setAnomalieEnvoi] = useState('')
  const [pushActif, setPushActif] = useState(false)
  const [confirmManuelModal, setConfirmManuelModal] = useState(null)
  const [prefs, setPrefs] = useState({ notif_email: false, notif_whatsapp: false, notif_push: false })
  const [whatsappModal, setWhatsappModal] = useState(false)
  const [prefsMsg, setPrefsMsg] = useState('')
  const wsRef = useRef(null)
  const reconnectRef = useRef(null)
  const refreshIntervalRef = useRef(null)
  const navigate = useNavigate()



  const getHeaders = useCallback(async () => {
   
    if (tokenExpirerDans(60)) {
      const ok = await rafraichirToken()
      if (!ok) { navigate('/login'); return null }
    }
    return { Authorization: `Bearer ${getToken()}` }
  }, [navigate])

  

  const rafraichir = useCallback(async () => {
    const headers = await getHeaders()
    if (!headers) return
    axios.get(`${API}/bagages/mes-bagages`, { headers }).then(r => setBagages(r.data))
    axios.get(`${API}/detections/notifications`, { headers }).then(r => setNotifications(r.data))
  }, [getHeaders])

  

  const connecterWS = useCallback(async () => {
   
    const headers = await getHeaders()
    if (!headers) return

    let wsToken
    try {
      const res = await axios.get(`${API}/auth/ws-token`, { headers })
      wsToken = res.data.ws_token
    } catch {
      reconnectRef.current = setTimeout(() => connecterWS(), 5000)
      return
    }

    try {
      const ws = new WebSocket(`${WS_URL}/ws/${wsToken}`)
      wsRef.current = ws

      ws.onopen = () => {
        console.log('[WS] Connecté ✅')
        const ping = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) ws.send('ping')
        }, 30000)
        ws._ping = ping
      }

      ws.onclose = (e) => {
        if (ws._ping) clearInterval(ws._ping)
        
        const delai = e.code === 4001 ? 1000 : 3000
        reconnectRef.current = setTimeout(() => connecterWS(), delai)
      }

      ws.onerror = () => ws.close()

      ws.onmessage = (event) => {
        if (event.data === 'pong') return
        try { JSON.parse(event.data); rafraichir() } catch {}
      }
    } catch {
      reconnectRef.current = setTimeout(() => connecterWS(), 3000)
    }
  }, [getHeaders, rafraichir])

  

  useEffect(() => {
    if (!getToken()) { navigate('/login'); return }

    rafraichir()
    const interval = setInterval(rafraichir, 10000)

    
    refreshIntervalRef.current = setInterval(async () => {
      if (tokenExpirerDans(120)) {
        const ok = await rafraichirToken()
        if (!ok) navigate('/login')
      }
    }, 4 * 60 * 1000)

    getHeaders().then(headers => {
      if (!headers) return
      axios.get(`${API}/auth/profil`, { headers }).then(r => {
        setPrefs({
          notif_email: r.data.notif_email,
          notif_whatsapp: r.data.notif_whatsapp,
          notif_push: r.data.notif_push,
        })
      }).catch(() => {})
    })

    connecterWS()

    if ('serviceWorker' in navigator && 'PushManager' in window) {
      navigator.serviceWorker.ready.then(reg => {
        reg.pushManager.getSubscription().then(sub => { if (sub) setPushActif(true) })
      })
    }

    return () => {
      clearInterval(interval)
      clearInterval(refreshIntervalRef.current)
      if (reconnectRef.current) clearTimeout(reconnectRef.current)
      if (wsRef.current) {
        wsRef.current.onclose = null
        if (wsRef.current._ping) clearInterval(wsRef.current._ping)
        wsRef.current.close()
      }
    }
  }, [])

  

  const activerNotifications = async () => {
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
      alert('Notifications non supportées sur ce navigateur'); return
    }
    try {
      const headers = await getHeaders()
      if (!headers) return
      const reg = await navigator.serviceWorker.register('/sw.js')
      await navigator.serviceWorker.ready
      const res = await fetch('/api/push/vapid-public-key')
      const { publicKey } = await res.json()
      const base64 = publicKey.replace(/-/g, '+').replace(/_/g, '/')
      const padding = '='.repeat((4 - base64.length % 4) % 4)
      const rawData = window.atob(base64 + padding)
      const applicationServerKey = new Uint8Array([...rawData].map(c => c.charCodeAt(0)))
      const existingSub = await reg.pushManager.getSubscription()
      if (existingSub) await existingSub.unsubscribe()
      const permission = await Notification.requestPermission()
      if (permission !== 'granted') { alert('❌ Permission refusée'); return }
      const subscription = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey })
      await fetch('/api/push/subscribe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...headers },
        body: JSON.stringify({ subscription: subscription.toJSON() })
      })
      setPushActif(true)
      alert('✅ Notifications activées !')
    } catch (e) { alert('Erreur: ' + e.message) }
  }

  const sauvegarderPrefs = async () => {
    try {
      const headers = await getHeaders()
      if (!headers) return
      await axios.patch(`${API}/auth/profil`, prefs, { headers })
      setPrefsMsg('✅ Préférences sauvegardées !')
      setTimeout(() => setPrefsMsg(''), 3000)
    } catch {
      setPrefsMsg('❌ Erreur lors de la sauvegarde')
      setTimeout(() => setPrefsMsg(''), 3000)
    }
  }

  const confirmerReception = async (id) => {
    try {
      const headers = await getHeaders()
      if (!headers) return
      await axios.post(`${API}/detections/confirmer/${id}`, {}, { headers })
      setBagages(prev => prev.map(b => b.id === id ? { ...b, statut: 'recupere' } : b))
      setConfirmManuelModal(null)
    } catch (e) { alert(e.response?.data?.detail || 'Erreur') }
  }

  const ouvrirAnomalieModal = (bagage) => {
    setAnomalieModal({ bagage_id: bagage.id, code_barre: bagage.code_barre })
    setAnomalieType('identification_incorrecte')
    setAnomalieDesc('')
    setAnomalieEnvoi('')
  }

  const envoyerAnomalie = async () => {
    if (!anomalieModal) return
    try {
      const headers = await getHeaders()
      if (!headers) return
      await axios.post(
        `${API}/detections/anomalie/${anomalieModal.bagage_id}`,
        { type: anomalieType, description: anomalieDesc },
        { headers }
      )
      setAnomalieEnvoi('ok')
      setTimeout(async () => {
        setAnomalieModal(null)
        rafraichir()
      }, 1500)
    } catch { setAnomalieEnvoi('erreur') }
  }

  const deconnexion = () => {
    localStorage.removeItem('token')
    localStorage.removeItem('refresh_token')
    navigate('/login')
  }

 

  const statutCouleur = (statut) => {
    if (statut === 'recupere') return '#16a34a'
    if (statut === 'detecte') return '#2563eb'
    if (statut === 'surveillance_active') return '#f59e0b'
    return '#6b7280'
  }

  const statutLabel = (statut) => {
    if (statut === 'recupere') return '✅ Récupéré'
    if (statut === 'detecte') return '🔵 Détecté'
    if (statut === 'surveillance_active') return '⚠️ En vérification'
    if (statut === 'enregistre') return '⏳ En attente de détection'
    return '⏳ En attente'
  }

  const afficherDate = (date_envoi) => {
    const d = new Date(date_envoi.replace(' ', 'T') + 'Z')
    return d.toLocaleString('fr-FR', { timeZone: 'Africa/Tunis' })
  }

  const typesAnomalie = [
    { value: 'identification_incorrecte', label: "Identification incorrecte — ce bagage ne m'appartient pas" },
    { value: 'bagage_endommage', label: 'Bagage endommagé ou ouvert' },
    { value: 'bagage_manquant', label: 'Bagage non retrouvé malgré la notification' },
    { value: 'autre', label: 'Autre problème' },
  ]

  const canaux = [
    { key: 'notif_email', icon: '📧', label: 'Email', desc: 'Notification par email', color: '#2563eb', bg: '#eff6ff' },
    { key: 'notif_whatsapp', icon: '💬', label: 'WhatsApp', desc: 'Message WhatsApp', color: '#16a34a', bg: '#f0fdf4' },
    { key: 'notif_push', icon: '🔔', label: 'Notification Push', desc: "Alerte sur l'appareil", color: '#7c3aed', bg: '#f5f3ff' },
  ]



  return (
    <div style={st.container}>

      {anomalieModal && (
        <div style={st.overlay}>
          <div style={st.modal}>
            <h3 style={st.modalTitre}>Signaler une anomalie</h3>
            <p style={st.modalSous}>Bagage : <strong>{anomalieModal.code_barre}</strong></p>
            <label style={st.label}>Type d'anomalie</label>
            <select style={st.select} value={anomalieType} onChange={e => setAnomalieType(e.target.value)}>
              {typesAnomalie.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
            <label style={st.label}>Description (optionnelle)</label>
            <textarea style={st.textarea} placeholder="Décrivez le problème..."
              value={anomalieDesc} onChange={e => setAnomalieDesc(e.target.value)} rows={3} />
            {anomalieEnvoi === 'ok' && <p style={st.successMsg}>Anomalie signalée.</p>}
            {anomalieEnvoi === 'erreur' && <p style={st.erreurMsg}>Erreur lors de l'envoi.</p>}
            <div style={st.modalBtns}>
              <button style={st.btnAnnuler} onClick={() => setAnomalieModal(null)}>Annuler</button>
              <button style={st.btnEnvoyer} onClick={envoyerAnomalie} disabled={anomalieEnvoi === 'ok'}>
                Envoyer le signalement
              </button>
            </div>
          </div>
        </div>
      )}

      {confirmManuelModal && (
        <div style={st.overlay}>
          <div style={st.modal}>
            <h3 style={st.modalTitre}>📦 Récupération manuelle</h3>
            <p style={st.modalSous}>Bagage : <strong>{confirmManuelModal.code_barre}</strong></p>
            <p style={{ color: '#475569', fontSize: '0.95rem', marginBottom: '1rem' }}>
              Votre bagage n'a pas encore été détecté sur le tapis.<br />
              Confirmez-vous l'avoir récupéré directement ?
            </p>
            <div style={st.modalBtns}>
              <button style={st.btnAnnuler} onClick={() => setConfirmManuelModal(null)}>Annuler</button>
              <button style={st.btnEnvoyer} onClick={() => confirmerReception(confirmManuelModal.id)}>
                ✅ Oui, je l'ai récupéré
              </button>
            </div>
          </div>
        </div>
      )}

      {whatsappModal && (
        <div style={st.overlay}>
          <div style={st.modal}>
            <h3 style={st.modalTitre}>💬 Activer WhatsApp</h3>
            <p style={{ color: '#475569', fontSize: '0.95rem', marginBottom: '1rem' }}>
              Pour recevoir les notifications WhatsApp, envoyez ce message depuis votre WhatsApp :
            </p>
            <div style={{ background: '#f0fdf4', border: '1px solid #16a34a', borderRadius: '8px', padding: '1rem', textAlign: 'center', marginBottom: '1rem' }}>
              <p style={{ margin: '0 0 0.5rem', fontWeight: '700', fontSize: '1rem', color: '#16a34a' }}>
                join written-substance
              </p>
              <p style={{ margin: 0, fontSize: '0.85rem', color: '#374151' }}>
                Au numéro WhatsApp : <strong>+1 415 523 8886</strong>
              </p>
            </div>
            <p style={{ color: '#6b7280', fontSize: '0.82rem', marginBottom: '1.25rem' }}>
              ✅ Une fois le message envoyé et confirmé par Twilio, vous recevrez les notifications WhatsApp.
            </p>
            <button style={{ ...st.btnEnvoyer, width: '100%' }} onClick={() => setWhatsappModal(false)}>
              J'ai envoyé le message ✅
            </button>
          </div>
        </div>
      )}

      <div style={st.header}>
        <h1 style={st.title}>🧳 BagTrack</h1>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <button
            style={{ ...st.btnNotif, background: pushActif ? '#16a34a' : 'transparent' }}
            onClick={activerNotifications}
            title={pushActif ? 'Notifications activées' : 'Activer les notifications'}
          >
            {pushActif ? '🔔✅' : '🔔'}
          </button>
          <button style={st.btnLogout} onClick={deconnexion}>Quitter</button>
        </div>
      </div>

      <div style={st.body}>
        {!pushActif && (
          <div style={st.bannerPush}>
            <p style={{ margin: '0 0 0.5rem', fontWeight: '600', color: '#92400e' }}>
              🔔 Activer les notifications push
            </p>
            <p style={{ margin: '0 0 0.75rem', fontSize: '0.85rem', color: '#78350f' }}>
              Clique sur le bouton 🔔 en haut à droite pour recevoir les alertes bagage
            </p>
            <button onClick={activerNotifications} style={st.btnActiverPush}>Activer maintenant</button>
          </div>
        )}

        <div style={st.section}>
          <div style={st.sectionHeader}>
            <h2 style={{ ...st.sectionTitle, marginBottom: 0 }}>Mes bagages</h2>
            <button style={st.btnAdd} onClick={() => navigate('/checkin')}>+ Enregistrer</button>
          </div>
          {bagages.length === 0 && <p style={st.vide}>Aucun bagage enregistré</p>}
          {bagages.map(b => (
            <div key={b.id} style={st.bagageCard}>
              <div style={st.bagageInfo}>
                <span style={st.codeBarre}>📦 {b.code_barre}</span>
                <span style={{ ...st.statut2, color: statutCouleur(b.statut) }}>{statutLabel(b.statut)}</span>
              </div>
              <div style={st.bagageDetails}>
                {b.couleur && <span>Couleur : {b.couleur}</span>}
                {b.forme && <span> · Forme : {b.forme}</span>}
              </div>
              <div style={st.bagageBtns}>
                {b.statut === 'detecte' && (
                  <button style={st.btnConfirmer} onClick={() => confirmerReception(b.id)}>
                    ✅ Confirmer la récupération
                  </button>
                )}
                {b.statut === 'enregistre' && (
                  <button style={st.btnManuel}
                    onClick={() => setConfirmManuelModal({ id: b.id, code_barre: b.code_barre })}>
                    🙋 J'ai récupéré mon bagage
                  </button>
                )}
                {(b.statut === 'detecte' || b.statut === 'surveillance_active') && (
                  <button style={st.btnAnomalie} onClick={() => ouvrirAnomalieModal(b)}>
                    ⚠️ Signaler une anomalie
                  </button>
                )}
                {b.statut === 'surveillance_active' && (
                  <span style={st.badgeSurveillance}>En cours de vérification</span>
                )}
              </div>
            </div>
          ))}
        </div>

        <div style={st.section}>
          <h2 style={st.sectionTitle}>🔔 Mes préférences de notification</h2>
          <p style={{ color: '#6b7280', fontSize: '0.85rem', marginBottom: '1rem', marginTop: '-0.5rem' }}>
            Choisissez comment vous souhaitez être notifié lorsque votre bagage est détecté.
          </p>
          <div style={st.prefsGrid}>
            {canaux.map(c => (
              <div key={c.key}
                style={{ ...st.prefCard, border: prefs[c.key] ? `2px solid ${c.color}` : '2px solid #e5e7eb', background: prefs[c.key] ? c.bg : 'white' }}
                onClick={() => {
                  if (c.key === 'notif_whatsapp' && !prefs[c.key]) setWhatsappModal(true)
                  setPrefs(p => ({ ...p, [c.key]: !p[c.key] }))
                }}>
                <div style={st.prefIcon}>{c.icon}</div>
                <div style={{ flex: 1 }}>
                  <div style={st.prefLabel}>{c.label}</div>
                  <div style={st.prefDesc}>{c.desc}</div>
                </div>
                <div style={{ ...st.prefToggle, background: prefs[c.key] ? c.color : '#e5e7eb' }}>
                  {prefs[c.key] ? '✓' : ''}
                </div>
              </div>
            ))}
          </div>
          <button style={st.btnSauvegarder} onClick={sauvegarderPrefs}>
            💾 Sauvegarder mes préférences
          </button>
          {prefsMsg && (
            <p style={{ marginTop: '0.75rem', fontSize: '0.875rem', textAlign: 'center', color: prefsMsg.includes('✅') ? '#16a34a' : '#dc2626' }}>
              {prefsMsg}
            </p>
          )}
        </div>

        <div style={st.section}>
          <h2 style={st.sectionTitle}>Notifications</h2>
          {notifications.length === 0 && <p style={st.vide}>Aucune notification</p>}
          {notifications.map(n => (
            <div key={n.id} style={st.notifCard}>
              <p style={st.notifMessage}>{n.message}</p>
              {n.id_detection && (
                <img src={`${API}/detections/photo/${n.id_detection}?t=${n.id}`}
                  alt="Photo détection" style={st.photoDetection}
                  onError={e => e.target.style.display = 'none'} />
              )}
              <p style={st.notifDate}>{afficherDate(n.date_envoi)}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

const st = {
  container: { minHeight: '100vh', background: '#f0f4f8', fontFamily: 'sans-serif' },
  header: { background: '#2563eb', color: 'white', padding: '1rem 2rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' },
  title: { margin: 0, fontSize: '1.5rem' },
  btnLogout: { background: 'transparent', border: '1px solid white', color: 'white', padding: '0.4rem 0.8rem', borderRadius: '6px', cursor: 'pointer' },
  btnNotif: { border: '1px solid white', color: 'white', padding: '0.4rem 0.6rem', borderRadius: '6px', cursor: 'pointer', fontSize: '1rem' },
  body: { padding: '1.5rem', maxWidth: '700px', margin: '0 auto' },
  bannerPush: { background: '#fef3c7', border: '1px solid #f59e0b', borderRadius: '8px', padding: '1rem', marginBottom: '1rem', textAlign: 'center' },
  btnActiverPush: { background: '#f59e0b', color: 'white', border: 'none', padding: '0.5rem 1.5rem', borderRadius: '8px', cursor: 'pointer', fontWeight: '600' },
  section: { background: 'white', borderRadius: '12px', padding: '1.5rem', marginBottom: '1.5rem', boxShadow: '0 2px 8px rgba(0,0,0,0.08)' },
  sectionHeader: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' },
  sectionTitle: { margin: '0 0 1rem', fontSize: '1.1rem', fontWeight: '700' },
  btnAdd: { background: '#2563eb', color: 'white', border: 'none', padding: '0.5rem 1rem', borderRadius: '8px', cursor: 'pointer' },
  vide: { color: '#9ca3af', textAlign: 'center', padding: '1rem' },
  bagageCard: { border: '1px solid #e5e7eb', borderRadius: '8px', padding: '1rem', marginBottom: '0.75rem' },
  bagageInfo: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.25rem' },
  codeBarre: { fontWeight: '600' },
  statut2: { fontSize: '0.85rem', fontWeight: '600' },
  bagageDetails: { color: '#6b7280', fontSize: '0.875rem', marginBottom: '0.5rem' },
  bagageBtns: { display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.5rem' },
  btnConfirmer: { background: '#dcfce7', color: '#16a34a', border: '1px solid #16a34a', padding: '0.5rem 1rem', borderRadius: '6px', cursor: 'pointer', fontSize: '0.875rem' },
  btnManuel: { background: '#eff6ff', color: '#2563eb', border: '1px solid #2563eb', padding: '0.5rem 1rem', borderRadius: '6px', cursor: 'pointer', fontSize: '0.875rem' },
  btnAnomalie: { background: '#fef3c7', color: '#d97706', border: '1px solid #d97706', padding: '0.5rem 1rem', borderRadius: '6px', cursor: 'pointer', fontSize: '0.875rem' },
  badgeSurveillance: { background: '#fef3c7', color: '#d97706', padding: '0.4rem 0.75rem', borderRadius: '6px', fontSize: '0.8rem', fontWeight: '600' },
  prefsGrid: { display: 'flex', flexDirection: 'column', gap: '0.75rem', marginBottom: '1rem' },
  prefCard: { borderRadius: '12px', padding: '1rem', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '1rem', transition: 'all 0.2s', userSelect: 'none' },
  prefIcon: { fontSize: '1.8rem', flexShrink: 0 },
  prefLabel: { fontWeight: '700', fontSize: '0.95rem', color: '#1e3a5f', flex: 1 },
  prefDesc: { fontSize: '0.78rem', color: '#6b7280' },
  prefToggle: { width: '28px', height: '28px', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'white', fontSize: '0.9rem', fontWeight: '700', flexShrink: 0, transition: 'background 0.2s' },
  btnSauvegarder: { width: '100%', padding: '0.75rem', background: '#2563eb', color: 'white', border: 'none', borderRadius: '8px', cursor: 'pointer', fontWeight: '600', fontSize: '0.95rem' },
  notifCard: { borderLeft: '3px solid #2563eb', paddingLeft: '1rem', marginBottom: '0.75rem' },
  notifMessage: { margin: '0 0 0.25rem', fontSize: '0.9rem' },
  photoDetection: { width: '100%', borderRadius: '8px', marginTop: '0.5rem', maxHeight: '200px', objectFit: 'cover' },
  notifDate: { margin: '0.5rem 0 0', color: '#9ca3af', fontSize: '0.8rem' },
  overlay: { position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, background: 'rgba(0,0,0,0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000, padding: '1rem' },
  modal: { background: 'white', borderRadius: '12px', padding: '1.5rem', width: '100%', maxWidth: '480px', boxShadow: '0 8px 32px rgba(0,0,0,0.2)' },
  modalTitre: { margin: '0 0 0.25rem', fontSize: '1.1rem', color: '#1e3a5f' },
  modalSous: { margin: '0 0 1.25rem', fontSize: '0.9rem', color: '#6b7280' },
  label: { display: 'block', fontSize: '0.85rem', fontWeight: '600', color: '#374151', marginBottom: '0.4rem', marginTop: '0.75rem' },
  select: { width: '100%', padding: '0.65rem', borderRadius: '8px', border: '1px solid #e0e0e0', fontSize: '0.9rem' },
  textarea: { width: '100%', padding: '0.65rem', borderRadius: '8px', border: '1px solid #e0e0e0', fontSize: '0.9rem', resize: 'vertical', boxSizing: 'border-box' },
  modalBtns: { display: 'flex', gap: '0.75rem', marginTop: '1.25rem' },
  btnAnnuler: { flex: 1, padding: '0.7rem', background: '#f3f4f6', border: '1px solid #e0e0e0', borderRadius: '8px', cursor: 'pointer', fontSize: '0.9rem' },
  btnEnvoyer: { flex: 2, padding: '0.7rem', background: '#2563eb', color: 'white', border: 'none', borderRadius: '8px', cursor: 'pointer', fontSize: '0.9rem', fontWeight: '600' },
  successMsg: { color: '#16a34a', background: '#dcfce7', padding: '0.6rem 1rem', borderRadius: '8px', fontSize: '0.875rem', margin: '0.75rem 0 0' },
  erreurMsg: { color: '#dc2626', background: '#fee2e2', padding: '0.6rem 1rem', borderRadius: '8px', fontSize: '0.875rem', margin: '0.75rem 0 0' },
}