import { useState, useEffect } from 'react'
import axios from 'axios'
import { useNavigate } from 'react-router-dom'

const API = '/api'

const statutCouleur = (statut) => {
  if (statut === 'recupere') return { bg: '#dcfce7', color: '#16a34a' }
  if (statut === 'detecte') return { bg: '#dbeafe', color: '#2563eb' }
  if (statut === 'surveillance_active') return { bg: '#fef3c7', color: '#d97706' }
  return { bg: '#f3f4f6', color: '#6b7280' }
}

const typeAnomalieIcon = (type) => {
  if (type === 'identification_incorrecte') return '🔍'
  if (type === 'bagage_endommage') return '⚠️'
  if (type === 'bagage_non_retrouve') return '❓'
  return '📋'
}

const typeAnomalieLabel = (type) => {
  if (type === 'identification_incorrecte') return 'Identification incorrecte'
  if (type === 'bagage_endommage') return 'Bagage endommagé'
  if (type === 'bagage_non_retrouve') return 'Bagage non retrouvé'
  return type || 'Autre'
}

function ModalResolution({ anomalie, onClose, onConfirm }) {
  const [note, setNote] = useState('')
  const [nouveauStatut, setNouveauStatut] = useState('detecte')
  const [loading, setLoading] = useState(false)

  const statutOptions = [
    { value: 'detecte', label: '🔵 Détecté — bagage localisé sur tapis', color: '#2563eb' },
    { value: 'enregistre', label: '⚪ Enregistré — remettre en attente', color: '#6b7280' },
    { value: 'surveillance_active', label: '🟡 Surveillance active — garder sous observation', color: '#d97706' },
    { value: 'recupere', label: '🟢 Récupéré — bagage remis au passager', color: '#16a34a' },
  ]

  const handleConfirm = async () => {
    setLoading(true)
    await onConfirm(anomalie.id, { note, nouveau_statut_bagage: nouveauStatut })
    setLoading(false)
    onClose()
  }

  return (
    <div style={ms.overlay} onClick={onClose}>
      <div style={ms.modal} onClick={e => e.stopPropagation()}>
        <div style={ms.modalHeader}>
          <div style={ms.modalHeaderLeft}>
            <div style={ms.modalIcon}>🛠️</div>
            <div>
              <h2 style={ms.modalTitle}>Résolution d'anomalie</h2>
              <p style={ms.modalSubtitle}>Anomalie #{anomalie.id} — signalée le {new Date(anomalie.date).toLocaleString('fr-FR')}</p>
            </div>
          </div>
          <button style={ms.btnClose} onClick={onClose}>✕</button>
        </div>

        <div style={ms.infoGrid}>
          <div style={ms.infoCard}>
            <div style={ms.infoLabel}>Type d'anomalie</div>
            <div style={ms.infoValue}>
              <span style={ms.infoIcon}>{typeAnomalieIcon(anomalie.type)}</span>
              {typeAnomalieLabel(anomalie.type)}
            </div>
          </div>
          <div style={ms.infoCard}>
            <div style={ms.infoLabel}>Bagage concerné</div>
            <div style={ms.infoValue}>
              <span style={ms.infoIcon}>🧳</span>
              {anomalie.code_barre || `#${anomalie.id_bagage}`}
            </div>
          </div>
          <div style={ms.infoCard}>
            <div style={ms.infoLabel}>Passager</div>
            <div style={ms.infoValue}>
              <span style={ms.infoIcon}>👤</span>
              {anomalie.passager_prenom && anomalie.passager_nom
                ? `${anomalie.passager_prenom} ${anomalie.passager_nom}`
                : `Passager #${anomalie.id_bagage}`}
            </div>
          </div>
        </div>

        {anomalie.description && (
          <div style={ms.descriptionBox}>
            <div style={ms.descLabel}>💬 Message du passager</div>
            <p style={ms.descText}>"{anomalie.description}"</p>
          </div>
        )}

        <div style={ms.divider} />

        <div style={ms.section}>
          <label style={ms.label}>
            📋 Nouveau statut du bagage
            <span style={ms.required}>*</span>
          </label>
          <div style={ms.statutGrid}>
            {statutOptions.map(opt => (
              <div
                key={opt.value}
                style={{
                  ...ms.statutOption,
                  border: nouveauStatut === opt.value ? `2px solid ${opt.color}` : '2px solid #e5e7eb',
                  background: nouveauStatut === opt.value ? `${opt.color}10` : 'white',
                }}
                onClick={() => setNouveauStatut(opt.value)}
              >
                <div style={{
                  width: '16px', height: '16px', borderRadius: '50%',
                  border: nouveauStatut === opt.value ? `5px solid ${opt.color}` : '2px solid #d1d5db',
                  flexShrink: 0, marginTop: '2px'
                }} />
                <span style={{ fontSize: '0.88rem', color: '#374151', lineHeight: 1.4 }}>
                  {opt.label}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div style={ms.section}>
          <label style={ms.label}>📝 Note de résolution <span style={ms.optional}>(optionnel)</span></label>
          <textarea
            style={ms.textarea}
            placeholder="Ex: Bagage vérifié manuellement sur tapis 3..."
            value={note}
            onChange={e => setNote(e.target.value)}
            rows={3}
          />
        </div>

        <div style={ms.modalFooter}>
          <button style={ms.btnAnnuler} onClick={onClose}>Annuler</button>
          <button
            style={{ ...ms.btnConfirmer, opacity: loading ? 0.7 : 1 }}
            onClick={handleConfirm}
            disabled={loading}
          >
            {loading ? '⏳ Traitement...' : '✅ Confirmer la résolution'}
          </button>
        </div>
      </div>
    </div>
  )
}

export default function Dashboard() {
  const [stats, setStats] = useState(null)
  const [bagages, setBagages] = useState([])
  const [anomalies, setAnomalies] = useState([])
  const [dispositifs, setDispositifs] = useState([])
  const [vols, setVols] = useState([])
  const [tapis, setTapis] = useState([])
  const [performance, setPerformance] = useState(null)
  const [onglet, setOnglet] = useState('kpi')
  const [filtreBagage, setFiltreBagage] = useState('')
  const [filtreAnomalie, setFiltreAnomalie] = useState('ouvert')
  const [nouveauVol, setNouveauVol] = useState({ numero_vol: '', aeroport_depart: '', aeroport_arrivee: '' })
  const [nouveauDispositif, setNouveauDispositif] = useState({ emplacement: '', type: 'camera', id_tapis: '', distance: '' })
  const [modalAnomalie, setModalAnomalie] = useState(null)
  const [toast, setToast] = useState(null)
  const [seuilMinutes, setSeuilMinutes] = useState(10)
  const [autorise, setAutorise] = useState(false)
  const navigate = useNavigate()

  const chargerTout = () => {
    axios.get(`${API}/admin/stats`).then(r => setStats(r.data))
    axios.get(`${API}/admin/bagages`).then(r => setBagages(r.data))
    axios.get(`${API}/admin/anomalies`).then(r => setAnomalies(r.data))
    axios.get(`${API}/admin/dispositifs`).then(r => setDispositifs(r.data))
    axios.get(`${API}/admin/vols`).then(r => setVols(r.data))
    axios.get(`${API}/admin/tapis`).then(r => setTapis(r.data))
    axios.get(`${API}/admin/performance`).then(r => setPerformance(r.data))
  }

  useEffect(() => {
  const token = localStorage.getItem('token')
  if (!token) { 
    window.location.href = '/login'
    return 
  }

  axios.get(`${API}/auth/profil`, { headers: { Authorization: `Bearer ${token}` } })
    .then(r => {
      if (r.data.role !== 'admin') {
        window.location.href = '/tracking'
      } else {
        setAutorise(true)
        chargerTout()
      }
    })
    .catch(() => { window.location.href = '/login' })
}, [])

  const afficherToast = (msg, type = 'success') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3500)
  }

  const confirmerResolution = async (id, data) => {
    try {
      await axios.patch(`${API}/admin/anomalies/${id}/resoudre`, data)
      chargerTout()
      afficherToast('Anomalie résolue avec succès ✓')
    } catch (e) {
      afficherToast('Erreur lors de la résolution', 'error')
    }
  }

  const ajouterVol = async () => {
    if (!nouveauVol.numero_vol || !nouveauVol.aeroport_depart || !nouveauVol.aeroport_arrivee) return
    await axios.post(`${API}/admin/vols`, nouveauVol)
    setNouveauVol({ numero_vol: '', aeroport_depart: '', aeroport_arrivee: '' })
    chargerTout()
    afficherToast('Vol ajouté ✓')
  }

  const supprimerVol = async (id) => {
    if (!window.confirm('Supprimer ce vol ?')) return
    await axios.delete(`${API}/admin/vols/${id}`)
    chargerTout()
    afficherToast('Vol supprimé')
  }

  const assignerVolATapis = async (tapisId, volId) => {
    await axios.patch(`${API}/admin/tapis/${tapisId}`, {
      id_vol: volId ? parseInt(volId) : null
    })
    chargerTout()
    afficherToast('Vol assigné au tapis ✓')
  }

  const ajouterDispositif = async () => {
    if (!nouveauDispositif.emplacement) return
    await axios.post(`${API}/admin/dispositifs`, {
      ...nouveauDispositif,
      id_tapis: nouveauDispositif.id_tapis ? parseInt(nouveauDispositif.id_tapis) : null,
      distance: nouveauDispositif.distance ? parseFloat(nouveauDispositif.distance) : null
    })
    setNouveauDispositif({ emplacement: '', type: 'camera', id_tapis: '', distance: '' })
    chargerTout()
    afficherToast('Dispositif ajouté ✓')
  }

  const supprimerDispositif = async (id) => {
    if (!window.confirm('Supprimer ce dispositif ?')) return
    await axios.delete(`${API}/admin/dispositifs/${id}`)
    chargerTout()
    afficherToast('Dispositif supprimé')
  }

  const toggleDispositif = async (id, estActif) => {
    await axios.patch(`${API}/admin/dispositifs/${id}/toggle`, { actif: !estActif })
    chargerTout()
    afficherToast(estActif ? '🔴 Dispositif désactivé' : '🟢 Dispositif activé ✓')
  }

  
  const verifierInactivite = async () => {
    try {
      const res = await axios.post(`${API}/admin/dispositifs/verifier-inactivite`, {
        seuil_minutes: parseInt(seuilMinutes)
      })
      afficherToast(`✓ ${res.data.message}`)
      chargerTout()
    } catch (e) {
      afficherToast('Erreur lors de la vérification', 'error')
    }
  }

  const bagagesFiltres = bagages.filter(b => !filtreBagage || b.statut === filtreBagage)
  const anomaliesFiltrees = anomalies.filter(a => !filtreAnomalie || a.statut === filtreAnomalie)

  const onglets = [
    { id: 'kpi', label: '📊 Performance' },
    { id: 'bagages', label: '🧳 Bagages' },
    { id: 'anomalies', label: '⚠️ Anomalies' },
    { id: 'dispositifs', label: '📷 Dispositifs' },
    { id: 'configuration', label: '⚙️ Configuration' },
  ]

  if (!autorise) return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#f0f4f8' }}>
      <p style={{ color: '#6b7280', fontSize: '1rem' }}>Vérification en cours...</p>
    </div>
  )

  return (
    <div style={s.container}>

      {toast && (
        <div style={{ ...s.toast, background: toast.type === 'error' ? '#dc2626' : '#16a34a' }}>
          {toast.msg}
        </div>
      )}

      {modalAnomalie && (
        <ModalResolution
          anomalie={modalAnomalie}
          onClose={() => setModalAnomalie(null)}
          onConfirm={confirmerResolution}
        />
      )}

      <div style={s.header}>
        <div style={s.headerLeft}>
          <div style={s.logoBox}>✈️</div>
          <div>
            <h1 style={s.title}>BagTrack — Administration</h1>
            <p style={s.subtitle}>Tableau de bord logistique</p>
          </div>
        </div>
        <div style={s.headerRight}>
          <button style={s.btnRefresh} onClick={chargerTout}>🔄 Rafraîchir</button>
          <button style={s.btnPassager} onClick={() => navigate('/tracking')}>👤 Vue passager</button>
        </div>
      </div>

      {stats && (
        <div style={s.statsGrid}>
          <StatCard label="Total bagages" valeur={stats.total_bagages} couleur="#2563eb" icon="🧳" />
          <StatCard label="En attente" valeur={stats.enregistres} couleur="#6b7280" icon="⏳" />
          <StatCard label="Détectés" valeur={stats.detectes} couleur="#d97706" icon="📍" />
          <StatCard label="Récupérés" valeur={stats.recuperes} couleur="#16a34a" icon="✅" />
          <StatCard label="Détections" valeur={stats.total_detections} couleur="#7c3aed" icon="🔍" />
          <StatCard label="Anomalies ouvertes" valeur={stats.anomalies_ouvertes} couleur="#dc2626" icon="⚠️" urgent={stats.anomalies_ouvertes > 0} />
        </div>
      )}

      <div style={s.onglets}>
        {onglets.map(o => (
          <button key={o.id}
            style={onglet === o.id ? s.ongletActif : s.onglet}
            onClick={() => setOnglet(o.id)}>
            {o.label}
            {o.id === 'anomalies' && stats?.anomalies_ouvertes > 0 && (
              <span style={s.badge_red}>{stats.anomalies_ouvertes}</span>
            )}
          </button>
        ))}
      </div>

      <div style={s.body}>

        {}
        {onglet === 'kpi' && performance && (
          <div>
            <div style={s.kpiGrid}>
              <KpiCard titre="Taux de récupération" valeur={`${performance.taux_recuperation}%`}
                description="Bagages récupérés / total enregistrés" couleur="#16a34a" />
              <KpiCard titre="Bagages en cours" valeur={performance.detectes}
                description="Détectés mais pas encore récupérés" couleur="#2563eb" />
              <KpiCard titre="Total récupérés" valeur={performance.recuperes}
                description="Bagages confirmés par les passagers" couleur="#7c3aed" />
            </div>
            <h3 style={s.sectionTitle}>Détections par dispositif</h3>
            <div style={s.tableWrap}>
              <table style={s.table}>
                <thead><tr style={s.thead}>
                  <th style={s.th}>Dispositif</th>
                  <th style={s.th}>Emplacement</th>
                  <th style={s.th}>Nb détections</th>
                  <th style={s.th}>Activité</th>
                </tr></thead>
                <tbody>
                  {performance.dispositifs.map(d => {
                    const max = Math.max(...performance.dispositifs.map(x => x.nb_detections), 1)
                    const pct = Math.round((d.nb_detections / max) * 100)
                    return (
                      <tr key={d.id} style={s.tr}>
                        <td style={s.td}>#{d.id}</td>
                        <td style={s.td}>{d.emplacement}</td>
                        <td style={s.td}><span style={{ ...s.badge, background: '#ede9fe', color: '#7c3aed' }}>{d.nb_detections}</span></td>
                        <td style={s.td}>
                          <div style={s.barBg}><div style={{ ...s.barFill, width: `${pct}%` }} /></div>
                        </td>
                      </tr>
                    )
                  })}
                  {performance.dispositifs.length === 0 && <tr><td colSpan={4} style={s.vide}>Aucune donnée</td></tr>}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {}
        {onglet === 'bagages' && (
          <div>
            <div style={s.filtreBar}>
              <span style={s.filtreLabel}>Filtrer :</span>
              {['', 'enregistre', 'detecte', 'recupere', 'surveillance_active'].map(f => (
                <button key={f} style={filtreBagage === f ? s.filtreBtnActif : s.filtreBtn}
                  onClick={() => setFiltreBagage(f)}>
                  {f === '' ? 'Tous' : f}
                </button>
              ))}
              <span style={s.filtreCount}>{bagagesFiltres.length} bagage(s)</span>
            </div>
            <div style={s.tableWrap}>
              <table style={s.table}>
                <thead><tr style={s.thead}>
                  <th style={s.th}>ID</th><th style={s.th}>Code barres</th>
                  <th style={s.th}>Statut</th><th style={s.th}>Couleur</th>
                  <th style={s.th}>Forme</th><th style={s.th}>Passager</th><th style={s.th}>Vol</th>
                </tr></thead>
                <tbody>
                  {bagagesFiltres.map(b => {
                    const sc = statutCouleur(b.statut)
                    return (
                      <tr key={b.id} style={s.tr}>
                        <td style={s.td}>{b.id}</td>
                        <td style={s.td}><strong>{b.code_barre}</strong></td>
                        <td style={s.td}><span style={{ ...s.badge, background: sc.bg, color: sc.color }}>{b.statut}</span></td>
                        <td style={s.td}>{b.couleur || '—'}</td>
                        <td style={s.td}>{b.forme || '—'}</td>
                        <td style={s.td}>#{b.id_passager}</td>
                        <td style={s.td}>{b.id_vol ? `#${b.id_vol}` : '—'}</td>
                      </tr>
                    )
                  })}
                  {bagagesFiltres.length === 0 && <tr><td colSpan={7} style={s.vide}>Aucun bagage</td></tr>}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {}
        {onglet === 'anomalies' && (
          <div>
            <div style={s.filtreBar}>
              <span style={s.filtreLabel}>Statut :</span>
              {[
                { val: 'ouvert', label: '⚠️ Ouvertes' },
                { val: 'resolu', label: '✅ Résolues' },
                { val: '', label: 'Toutes' },
              ].map(f => (
                <button key={f.val} style={filtreAnomalie === f.val ? s.filtreBtnActif : s.filtreBtn}
                  onClick={() => setFiltreAnomalie(f.val)}>
                  {f.label}
                </button>
              ))}
              <span style={s.filtreCount}>{anomaliesFiltrees.length} anomalie(s)</span>
            </div>
            <div style={s.tableWrap}>
              <table style={s.table}>
                <thead><tr style={s.thead}>
                  <th style={s.th}>ID</th><th style={s.th}>Type</th>
                  <th style={s.th}>Passager</th><th style={s.th}>Bagage</th>
                  <th style={s.th}>Description</th><th style={s.th}>Date signalement</th>
                  <th style={s.th}>Statut</th><th style={s.th}>Note résolution</th>
                  <th style={s.th}>Action</th>
                </tr></thead>
                <tbody>
                  {anomaliesFiltrees.map(a => (
                    <tr key={a.id} style={{ ...s.tr, background: a.statut === 'ouvert' ? '#fffbeb' : 'white' }}>
                      <td style={s.td}><strong>#{a.id}</strong></td>
                      <td style={s.td}><span style={s.typeTag}>{typeAnomalieIcon(a.type)} {typeAnomalieLabel(a.type)}</span></td>
                      <td style={s.td}>{a.passager_prenom && a.passager_nom ? `${a.passager_prenom} ${a.passager_nom}` : '—'}</td>
                      <td style={s.td}><span style={s.codeBarre}>{a.code_barre || `#${a.id_bagage}`}</span></td>
                      <td style={{ ...s.td, maxWidth: '180px', fontSize: '0.82rem', color: '#6b7280' }}>{a.description || '—'}</td>
                      <td style={{ ...s.td, fontSize: '0.82rem' }}>{new Date(a.date).toLocaleString('fr-FR')}</td>
                      <td style={s.td}>
                        <span style={{ ...s.badge, background: a.statut === 'ouvert' ? '#fee2e2' : '#dcfce7', color: a.statut === 'ouvert' ? '#dc2626' : '#16a34a' }}>
                          {a.statut === 'ouvert' ? '⚠️ Ouvert' : '✅ Résolu'}
                        </span>
                      </td>
                      <td style={{ ...s.td, maxWidth: '200px' }}>
                        {a.statut === 'resolu' ? (
                          <div>
                            {a.note_resolution && <div style={s.noteResolution}>{a.note_resolution}</div>}
                            {a.date_resolution && <div style={s.dateResolution}>{new Date(a.date_resolution).toLocaleString('fr-FR')}</div>}
                            {a.nouveau_statut_bagage && <span style={{ ...s.badge, ...statutCouleur(a.nouveau_statut_bagage), fontSize: '0.75rem' }}>→ {a.nouveau_statut_bagage}</span>}
                          </div>
                        ) : '—'}
                      </td>
                      <td style={s.td}>
                        {a.statut === 'ouvert'
                          ? <button style={s.btnResoudre} onClick={() => setModalAnomalie(a)}>🛠️ Résoudre</button>
                          : <span style={s.resolvedTag}>✓ Traité</span>}
                      </td>
                    </tr>
                  ))}
                  {anomaliesFiltrees.length === 0 && (
                    <tr><td colSpan={9} style={s.vide}>
                      {filtreAnomalie === 'ouvert' ? '✅ Aucune anomalie ouverte' : 'Aucune anomalie'}
                    </td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {}
        {onglet === 'dispositifs' && (
          <div>
            {}
            <div style={{ ...s.configSection, marginBottom: '1.5rem' }}>
              <h3 style={s.sectionTitle}>⏱ Désactivation automatique </h3>
              <p style={{ color: '#6b7280', fontSize: '0.85rem', marginBottom: '1rem', marginTop: '-0.5rem' }}>
                Désactive automatiquement les dispositifs n'ayant effectué aucune détection depuis X minutes.
              </p>
              <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
                <label style={{ fontSize: '0.9rem', fontWeight: '600', color: '#374151' }}>
                  Seuil d'inactivité :
                </label>
                <input
                  type="number"
                  style={{ ...s.input, flex: 'none', width: '80px' }}
                  value={seuilMinutes}
                  onChange={e => setSeuilMinutes(e.target.value)}
                  min={1}
                />
                <span style={{ fontSize: '0.9rem', color: '#6b7280' }}>minutes</span>
                <button style={s.btnAjouter} onClick={verifierInactivite}>
                  🔍 Vérifier &amp; désactiver automatiquement
                </button>
              </div>
            </div>

            {}
            <div style={s.tableWrap}>
              <table style={s.table}>
                <thead>
                  <tr style={s.thead}>
                    <th style={s.th}>ID</th>
                    <th style={s.th}>Emplacement</th>
                    <th style={s.th}>Type</th>
                    <th style={s.th}>Tapis</th>
                    <th style={s.th}>Distance</th>
                    <th style={s.th}>Détections</th>
                    <th style={s.th}>État</th>
                    <th style={s.th}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {dispositifs.map(d => (
                    <tr key={d.id} style={{ ...s.tr, opacity: d.actif === false ? 0.5 : 1 }}>
                      <td style={s.td}>{d.id}</td>
                      <td style={s.td}>{d.emplacement}</td>
                      <td style={s.td}>{d.type}</td>
                      <td style={s.td}>{d.id_tapis ? `#${d.id_tapis}` : '—'}</td>
                      <td style={s.td}>{d.distance != null ? `${d.distance} m` : '—'}</td>
                      <td style={s.td}>
                        <span style={{ ...s.badge, background: '#ede9fe', color: '#7c3aed' }}>{d.nb_detections}</span>
                      </td>
                      <td style={s.td}>
                        <span style={{
                          ...s.badge,
                          background: d.actif !== false ? '#dcfce7' : '#fee2e2',
                          color: d.actif !== false ? '#16a34a' : '#dc2626'
                        }}>
                          {d.actif !== false ? '🟢 Actif' : '🔴 Inactif'}
                        </span>
                      </td>
                      <td style={s.td}>
                        <div style={{ display: 'flex', gap: '0.5rem' }}>
                          <button
                            style={{
                              ...s.btnToggle,
                              background: d.actif !== false ? '#fef3c7' : '#dcfce7',
                              color: d.actif !== false ? '#d97706' : '#16a34a',
                              border: d.actif !== false ? '1px solid #d97706' : '1px solid #16a34a'
                            }}
                            onClick={() => toggleDispositif(d.id, d.actif !== false)}
                          >
                            {d.actif !== false ? '⏸ Désactiver' : '▶ Activer'}
                          </button>
                          <button style={s.btnSuppr} onClick={() => supprimerDispositif(d.id)}>Supprimer</button>
                        </div>
                      </td>
                    </tr>
                  ))}
                  {dispositifs.length === 0 && <tr><td colSpan={8} style={s.vide}>Aucun dispositif</td></tr>}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {}
        {onglet === 'configuration' && (
          <div style={s.configGrid}>

            {}
            <div style={s.configSection}>
              <h3 style={s.sectionTitle}>Gestion des vols</h3>
              <div style={s.formRow}>
                <input style={s.input} placeholder="Numéro vol (ex: TU404)" value={nouveauVol.numero_vol}
                  onChange={e => setNouveauVol({ ...nouveauVol, numero_vol: e.target.value })} />
                <input style={s.input} placeholder="Aéroport départ" value={nouveauVol.aeroport_depart}
                  onChange={e => setNouveauVol({ ...nouveauVol, aeroport_depart: e.target.value })} />
                <input style={s.input} placeholder="Aéroport arrivée" value={nouveauVol.aeroport_arrivee}
                  onChange={e => setNouveauVol({ ...nouveauVol, aeroport_arrivee: e.target.value })} />
                <button style={s.btnAjouter} onClick={ajouterVol}>+ Ajouter</button>
              </div>
              <table style={s.table}>
                <thead><tr style={s.thead}>
                  <th style={s.th}>ID</th><th style={s.th}>Numéro</th>
                  <th style={s.th}>Départ</th><th style={s.th}>Arrivée</th><th style={s.th}>Action</th>
                </tr></thead>
                <tbody>
                  {vols.map(v => (
                    <tr key={v.id} style={s.tr}>
                      <td style={s.td}>{v.id}</td>
                      <td style={s.td}><strong>{v.numero_vol}</strong></td>
                      <td style={s.td}>{v.aeroport_depart}</td>
                      <td style={s.td}>{v.aeroport_arrivee}</td>
                      <td style={s.td}><button style={s.btnSuppr} onClick={() => supprimerVol(v.id)}>Supprimer</button></td>
                    </tr>
                  ))}
                  {vols.length === 0 && <tr><td colSpan={5} style={s.vide}>Aucun vol</td></tr>}
                </tbody>
              </table>
            </div>

            {}
            <div style={s.configSection}>
              <h3 style={s.sectionTitle}>🛄 Associer un vol à un tapis</h3>
              <p style={{ color: '#6b7280', fontSize: '0.85rem', marginBottom: '1rem', marginTop: '-0.5rem' }}>
                Sélectionnez le vol desservi par chaque tapis.
              </p>
              <table style={s.table}>
                <thead>
                  <tr style={s.thead}>
                    <th style={s.th}>Tapis</th>
                    <th style={s.th}>Statut</th>
                    <th style={s.th}>Vol assigné</th>
                  </tr>
                </thead>
                <tbody>
                  {tapis.map(t => (
                    <tr key={t.id} style={s.tr}>
                      <td style={s.td}><strong>Tapis {t.numero}</strong></td>
                      <td style={s.td}>
                        <span style={{
                          ...s.badge,
                          background: t.statut === 'actif' ? '#dcfce7' : '#fee2e2',
                          color: t.statut === 'actif' ? '#16a34a' : '#dc2626'
                        }}>
                          {t.statut}
                        </span>
                      </td>
                      <td style={s.td}>
                        <select
                          style={{ ...s.input, maxWidth: '220px' }}
                          value={t.id_vol || ''}
                          onChange={e => assignerVolATapis(t.id, e.target.value)}
                        >
                          <option value="">— Aucun vol —</option>
                          {vols.map(v => (
                            <option key={v.id} value={v.id}>
                              {v.numero_vol} ({v.aeroport_depart} → {v.aeroport_arrivee})
                            </option>
                          ))}
                        </select>
                      </td>
                    </tr>
                  ))}
                  {tapis.length === 0 && (
                    <tr><td colSpan={3} style={s.vide}>Aucun tapis enregistré</td></tr>
                  )}
                </tbody>
              </table>
            </div>

            {}
            <div style={s.configSection}>
              <h3 style={s.sectionTitle}>Gestion des dispositifs</h3>
              <div style={s.formRow}>
                <input style={s.input} placeholder="Emplacement" value={nouveauDispositif.emplacement}
                  onChange={e => setNouveauDispositif({ ...nouveauDispositif, emplacement: e.target.value })} />
                <select style={s.input} value={nouveauDispositif.type}
                  onChange={e => setNouveauDispositif({ ...nouveauDispositif, type: e.target.value })}>
                  <option value="camera">Caméra</option>
                  <option value="scanner">Scanner</option>
                  <option value="rfid">RFID</option>
                </select>
                <input style={s.input} placeholder="ID tapis (optionnel)" type="number"
                  value={nouveauDispositif.id_tapis}
                  onChange={e => setNouveauDispositif({ ...nouveauDispositif, id_tapis: e.target.value })} />
                <input style={s.input} placeholder="Distance (m)" type="number" step="0.1"
                  value={nouveauDispositif.distance}
                  onChange={e => setNouveauDispositif({ ...nouveauDispositif, distance: e.target.value })} />
                <button style={s.btnAjouter} onClick={ajouterDispositif}>+ Ajouter</button>
              </div>
              <table style={s.table}>
                <thead><tr style={s.thead}>
                  <th style={s.th}>ID</th><th style={s.th}>Emplacement</th>
                  <th style={s.th}>Type</th><th style={s.th}>Tapis</th>
                  <th style={s.th}>Distance</th><th style={s.th}>Action</th>
                </tr></thead>
                <tbody>
                  {dispositifs.map(d => (
                    <tr key={d.id} style={s.tr}>
                      <td style={s.td}>{d.id}</td>
                      <td style={s.td}>{d.emplacement}</td>
                      <td style={s.td}>{d.type}</td>
                      <td style={s.td}>{d.id_tapis ? `#${d.id_tapis}` : '—'}</td>
                      <td style={s.td}>{d.distance ? `${d.distance} m` : '—'}</td>
                      <td style={s.td}><button style={s.btnSuppr} onClick={() => supprimerDispositif(d.id)}>Supprimer</button></td>
                    </tr>
                  ))}
                  {dispositifs.length === 0 && <tr><td colSpan={6} style={s.vide}>Aucun dispositif</td></tr>}
                </tbody>
              </table>
            </div>

          </div>
        )}
      </div>
    </div>
  )
}

function StatCard({ label, valeur, couleur, icon, urgent }) {
  return (
    <div style={{ ...s.statCard, boxShadow: urgent ? `0 0 0 2px #dc2626, 0 2px 8px rgba(0,0,0,0.07)` : '0 2px 8px rgba(0,0,0,0.07)' }}>
      <div style={{ fontSize: '1.5rem', marginBottom: '0.25rem' }}>{icon}</div>
      <div style={{ ...s.statValeur, color: couleur }}>{valeur}</div>
      <div style={s.statLabel}>{label}</div>
    </div>
  )
}

function KpiCard({ titre, valeur, description, couleur }) {
  return (
    <div style={{ ...s.kpiCard, borderLeft: `4px solid ${couleur}` }}>
      <div style={{ fontSize: '2rem', fontWeight: '800', color: couleur, marginBottom: '0.25rem' }}>{valeur}</div>
      <div style={{ fontWeight: '600', fontSize: '0.95rem', color: '#1e3a5f', marginBottom: '0.25rem' }}>{titre}</div>
      <div style={{ fontSize: '0.8rem', color: '#6b7280' }}>{description}</div>
    </div>
  )
}

const ms = {
  overlay: { position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.55)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000, backdropFilter: 'blur(3px)', padding: '1rem' },
  modal: { background: 'white', borderRadius: '16px', width: '100%', maxWidth: '620px', boxShadow: '0 25px 60px rgba(0,0,0,0.25)', overflow: 'hidden', maxHeight: '90vh', overflowY: 'auto' },
  modalHeader: { background: 'linear-gradient(135deg, #1e3a5f 0%, #2563eb 100%)', padding: '1.5rem', display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' },
  modalHeaderLeft: { display: 'flex', gap: '1rem', alignItems: 'center' },
  modalIcon: { fontSize: '2rem', background: 'rgba(255,255,255,0.15)', borderRadius: '12px', padding: '0.5rem', lineHeight: 1 },
  modalTitle: { margin: 0, color: 'white', fontSize: '1.2rem', fontWeight: '700' },
  modalSubtitle: { margin: '0.2rem 0 0', color: 'rgba(255,255,255,0.7)', fontSize: '0.82rem' },
  btnClose: { background: 'rgba(255,255,255,0.15)', border: 'none', color: 'white', width: '32px', height: '32px', borderRadius: '8px', cursor: 'pointer', fontSize: '1rem', display: 'flex', alignItems: 'center', justifyContent: 'center' },
  infoGrid: { display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1rem', padding: '1.25rem 1.5rem 0' },
  infoCard: { background: '#f8fafc', borderRadius: '10px', padding: '0.875rem' },
  infoLabel: { fontSize: '0.72rem', color: '#9ca3af', fontWeight: '600', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '0.4rem' },
  infoValue: { fontSize: '0.9rem', color: '#1e3a5f', fontWeight: '600', display: 'flex', alignItems: 'center', gap: '0.4rem' },
  infoIcon: { fontSize: '1rem' },
  descriptionBox: { margin: '1rem 1.5rem 0', background: '#fffbeb', border: '1px solid #fde68a', borderRadius: '10px', padding: '1rem' },
  descLabel: { fontSize: '0.78rem', color: '#92400e', fontWeight: '600', marginBottom: '0.4rem' },
  descText: { margin: 0, fontSize: '0.9rem', color: '#78350f', fontStyle: 'italic', lineHeight: 1.5 },
  divider: { height: '1px', background: '#f1f5f9', margin: '1.25rem 1.5rem' },
  section: { padding: '0 1.5rem 1.25rem' },
  label: { display: 'block', fontSize: '0.85rem', fontWeight: '700', color: '#374151', marginBottom: '0.75rem' },
  required: { color: '#dc2626', marginLeft: '0.2rem' },
  optional: { color: '#9ca3af', fontWeight: '400', marginLeft: '0.3rem' },
  statutGrid: { display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.6rem' },
  statutOption: { display: 'flex', alignItems: 'flex-start', gap: '0.6rem', padding: '0.75rem', borderRadius: '10px', cursor: 'pointer', transition: 'all 0.15s' },
  textarea: { width: '100%', borderRadius: '10px', border: '1px solid #e0e0e0', padding: '0.75rem', fontSize: '0.9rem', resize: 'vertical', fontFamily: 'inherit', color: '#374151', boxSizing: 'border-box', outline: 'none', lineHeight: 1.5 },
  modalFooter: { display: 'flex', gap: '0.75rem', padding: '1.25rem 1.5rem', background: '#f8fafc', borderTop: '1px solid #e5e7eb', justifyContent: 'flex-end' },
  btnAnnuler: { padding: '0.6rem 1.25rem', borderRadius: '8px', border: '1px solid #e0e0e0', background: 'white', color: '#6b7280', cursor: 'pointer', fontSize: '0.9rem', fontWeight: '600' },
  btnConfirmer: { padding: '0.6rem 1.5rem', borderRadius: '8px', border: 'none', background: 'linear-gradient(135deg, #16a34a, #15803d)', color: 'white', cursor: 'pointer', fontSize: '0.9rem', fontWeight: '700', boxShadow: '0 2px 8px rgba(22,163,74,0.35)' },
}

const s = {
  container: { minHeight: '100vh', background: '#f0f4f8', fontFamily: 'sans-serif', position: 'relative' },
  toast: { position: 'fixed', top: '1rem', right: '1rem', zIndex: 2000, color: 'white', padding: '0.75rem 1.25rem', borderRadius: '10px', fontWeight: '600', fontSize: '0.9rem', boxShadow: '0 4px 16px rgba(0,0,0,0.2)' },
  header: { background: 'linear-gradient(135deg, #1e3a5f 0%, #1e4d8c 100%)', color: 'white', padding: '1rem 2rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', boxShadow: '0 2px 12px rgba(0,0,0,0.15)' },
  headerLeft: { display: 'flex', alignItems: 'center', gap: '1rem' },
  logoBox: { fontSize: '1.8rem', background: 'rgba(255,255,255,0.15)', borderRadius: '10px', padding: '0.4rem 0.6rem' },
  title: { margin: 0, fontSize: '1.3rem', fontWeight: '800' },
  subtitle: { margin: '0.2rem 0 0', fontSize: '0.78rem', opacity: 0.65 },
  headerRight: { display: 'flex', gap: '0.75rem' },
  btnRefresh: { background: 'rgba(255,255,255,0.12)', border: '1px solid rgba(255,255,255,0.3)', color: 'white', padding: '0.4rem 0.9rem', borderRadius: '8px', cursor: 'pointer', fontSize: '0.85rem' },
  btnPassager: { background: 'rgba(255,255,255,0.12)', border: '1px solid rgba(255,255,255,0.3)', color: 'white', padding: '0.4rem 0.9rem', borderRadius: '8px', cursor: 'pointer', fontSize: '0.85rem' },
  statsGrid: { display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: '1rem', padding: '1.5rem 2rem' },
  statCard: { background: 'white', borderRadius: '12px', padding: '1.25rem', textAlign: 'center', transition: 'transform 0.15s' },
  statValeur: { fontSize: '1.8rem', fontWeight: '800', marginBottom: '0.2rem' },
  statLabel: { fontSize: '0.75rem', color: '#6b7280', fontWeight: '500' },
  onglets: { display: 'flex', padding: '0 2rem', borderBottom: '2px solid #e5e7eb', background: 'white' },
  onglet: { padding: '0.875rem 1.25rem', border: 'none', background: 'transparent', cursor: 'pointer', color: '#6b7280', fontSize: '0.88rem', display: 'flex', alignItems: 'center', gap: '0.4rem', whiteSpace: 'nowrap' },
  ongletActif: { padding: '0.875rem 1.25rem', border: 'none', background: 'transparent', cursor: 'pointer', color: '#2563eb', fontSize: '0.88rem', fontWeight: '700', borderBottom: '2px solid #2563eb', marginBottom: '-2px', display: 'flex', alignItems: 'center', gap: '0.4rem', whiteSpace: 'nowrap' },
  badge_red: { background: '#dc2626', color: 'white', borderRadius: '10px', padding: '0.1rem 0.4rem', fontSize: '0.72rem' },
  body: { padding: '1.5rem 2rem' },
  tableWrap: { overflowX: 'auto' },
  table: { width: '100%', borderCollapse: 'collapse', background: 'white', borderRadius: '12px', overflow: 'hidden', boxShadow: '0 2px 8px rgba(0,0,0,0.07)' },
  thead: { background: '#f8fafc' },
  th: { padding: '0.875rem 1rem', textAlign: 'left', fontSize: '0.75rem', fontWeight: '700', color: '#374151', textTransform: 'uppercase', letterSpacing: '0.05em', whiteSpace: 'nowrap' },
  tr: { borderTop: '1px solid #f1f5f9' },
  td: { padding: '0.75rem 1rem', fontSize: '0.88rem', color: '#374151', verticalAlign: 'middle' },
  badge: { padding: '0.25rem 0.6rem', borderRadius: '20px', fontSize: '0.78rem', fontWeight: '600', whiteSpace: 'nowrap' },
  vide: { textAlign: 'center', color: '#9ca3af', padding: '2.5rem', fontSize: '0.9rem' },
  typeTag: { fontSize: '0.82rem', color: '#374151', whiteSpace: 'nowrap' },
  codeBarre: { fontFamily: 'monospace', fontSize: '0.82rem', background: '#f3f4f6', padding: '0.2rem 0.5rem', borderRadius: '4px' },
  noteResolution: { fontSize: '0.8rem', color: '#374151', marginBottom: '0.25rem', fontStyle: 'italic' },
  dateResolution: { fontSize: '0.72rem', color: '#9ca3af', marginBottom: '0.25rem' },
  resolvedTag: { fontSize: '0.8rem', color: '#16a34a', fontWeight: '600' },
  filtreBar: { display: 'flex', gap: '0.5rem', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap' },
  filtreLabel: { fontSize: '0.82rem', color: '#6b7280', marginRight: '0.25rem', fontWeight: '600' },
  filtreBtn: { padding: '0.35rem 0.75rem', borderRadius: '20px', border: '1px solid #e5e7eb', background: 'white', cursor: 'pointer', fontSize: '0.82rem', color: '#374151' },
  filtreBtnActif: { padding: '0.35rem 0.75rem', borderRadius: '20px', border: '1px solid #2563eb', background: '#2563eb', cursor: 'pointer', fontSize: '0.82rem', color: 'white', fontWeight: '600' },
  filtreCount: { marginLeft: 'auto', fontSize: '0.82rem', color: '#6b7280' },
  btnResoudre: { background: 'linear-gradient(135deg, #1e3a5f, #2563eb)', color: 'white', border: 'none', padding: '0.4rem 0.9rem', borderRadius: '8px', cursor: 'pointer', fontSize: '0.82rem', fontWeight: '600', whiteSpace: 'nowrap', boxShadow: '0 2px 6px rgba(37,99,235,0.3)' },
  btnSuppr: { background: '#fee2e2', color: '#dc2626', border: '1px solid #dc2626', padding: '0.3rem 0.7rem', borderRadius: '6px', cursor: 'pointer', fontSize: '0.8rem' },
  btnToggle: { padding: '0.3rem 0.7rem', borderRadius: '6px', cursor: 'pointer', fontSize: '0.8rem', fontWeight: '600' },
  kpiGrid: { display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1rem', marginBottom: '2rem' },
  kpiCard: { background: 'white', borderRadius: '12px', padding: '1.5rem', boxShadow: '0 2px 8px rgba(0,0,0,0.07)' },
  sectionTitle: { fontSize: '1rem', fontWeight: '700', color: '#1e3a5f', margin: '0 0 1rem' },
  barBg: { background: '#f1f5f9', borderRadius: '4px', height: '8px', width: '120px' },
  barFill: { background: '#7c3aed', borderRadius: '4px', height: '8px', transition: 'width 0.3s' },
  configGrid: { display: 'flex', flexDirection: 'column', gap: '2rem' },
  configSection: { background: 'white', borderRadius: '12px', padding: '1.5rem', boxShadow: '0 2px 8px rgba(0,0,0,0.07)' },
  formRow: { display: 'flex', gap: '0.75rem', marginBottom: '1.25rem', flexWrap: 'wrap' },
  input: { padding: '0.6rem 0.75rem', borderRadius: '8px', border: '1px solid #e0e0e0', fontSize: '0.9rem', flex: 1, minWidth: '150px' },
  btnAjouter: { padding: '0.6rem 1.25rem', background: '#2563eb', color: 'white', border: 'none', borderRadius: '8px', cursor: 'pointer', fontWeight: '600', fontSize: '0.9rem', whiteSpace: 'nowrap' },
}