import React, { useEffect, useState } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ScrollView,
  Switch,
  Alert,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import { useAuth } from '../context/AuthContext';
import {
  addElectricityConnection,
  addHouseholdMember,
  deleteAccount,
  exportUserData,
  getSessions,
  linkMeterToConnection,
  revokeSession,
  updateMe,
  verifyElectricityConnection,
} from '../services/api';

export default function ProfileScreen({ onClose }) {
  const { theme, isDark, toggleTheme } = useTheme();
  const {
    user,
    preferences,
    households,
    activeHousehold,
    setActiveHouseholdId,
    isDemoMode,
    logout,
    exitDemoMode,
    refreshProfile,
  } = useAuth();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [budget, setBudget] = useState(String(preferences?.monthly_energy_budget || 250));
  const [notifPrefs, setNotifPrefs] = useState(
    preferences?.notification_preferences || { anomalies: true, billing: true, gamification: true, weekly_report: true }
  );
  const [sessions, setSessions] = useState([]);
  const [newAccNo, setNewAccNo] = useState('');
  const [newDiscom, setNewDiscom] = useState('MSEDCL');
  const [verifyProof, setVerifyProof] = useState('');
  const [meterInput, setMeterInput] = useState('');
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState('member');
  const [statusMsg, setStatusMsg] = useState('');
  const [exportedPreview, setExportedPreview] = useState(null);

  useEffect(() => {
    if (user) {
      getSessions().then(res => setSessions(res.sessions || [])).catch(() => {});
    }
  }, [user]);

  const handleSaveProfile = async () => {
    try {
      await updateMe({
        full_name: fullName,
        monthly_energy_budget: parseFloat(budget) || 250,
        notification_preferences: notifPrefs,
        preferred_theme: isDark ? 'dark' : 'light',
      });
      await refreshProfile();
      setStatusMsg('Profile & preferences saved.');
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleAddConnection = async () => {
    if (!activeHousehold || !newAccNo.trim()) return;
    try {
      await addElectricityConnection(activeHousehold.id, {
        consumer_account_number: newAccNo.trim(),
        discom: newDiscom,
      });
      setNewAccNo('');
      await refreshProfile();
      setStatusMsg('Connection added (status: Pending verification).');
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleVerifyConn = async connId => {
    if (!activeHousehold || !verifyProof.trim()) return;
    try {
      await verifyElectricityConnection(activeHousehold.id, connId, {
        target_status: 'verified',
        verification_proof: verifyProof.trim(),
      });
      setVerifyProof('');
      await refreshProfile();
      setStatusMsg('Connection verified!');
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleLinkMeter = async connId => {
    if (!activeHousehold || !meterInput.trim()) return;
    try {
      await linkMeterToConnection(activeHousehold.id, connId, meterInput.trim());
      setMeterInput('');
      await refreshProfile();
      setStatusMsg('Smart meter associated with household!');
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleInviteMember = async () => {
    if (!activeHousehold || !inviteEmail.trim()) return;
    try {
      await addHouseholdMember(activeHousehold.id, { email: inviteEmail.trim(), role: inviteRole });
      setInviteEmail('');
      await refreshProfile();
      setStatusMsg('Household member added.');
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleExport = async () => {
    try {
      const data = await exportUserData();
      setExportedPreview(JSON.stringify(data, null, 2).slice(0, 800));
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleDeleteAccount = async () => {
    Alert.alert('Delete Account', 'This permanently deletes your account and sessions.', [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Delete',
        style: 'destructive',
        onPress: async () => {
          await deleteAccount();
          await refreshProfile();
          onClose?.();
        },
      },
    ]);
  };

  if (isDemoMode && !user) {
    return (
      <ScrollView style={[styles.container, { backgroundColor: theme.bg }]} contentContainerStyle={styles.content}>
        <View style={styles.topBar}>
          <Text style={[styles.pageTitle, { color: theme.textPrimary }]}>Demo Profile</Text>
          {onClose && (
            <TouchableOpacity onPress={onClose}>
              <Ionicons name="close" size={24} color={theme.textPrimary} />
            </TouchableOpacity>
          )}
        </View>
        <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
          <Text style={[styles.cardTitle, { color: theme.textPrimary }]}>Isolated Demo Mode</Text>
          <Text style={{ color: theme.textSecondary, marginBottom: 14 }}>
            You are exploring BigBachat with isolated demonstration telemetry. Sign in or create an account to manage households, connections, and persistent XP.
          </Text>
          <TouchableOpacity onPress={exitDemoMode} style={[styles.primaryBtn, { backgroundColor: theme.primary }]}>
            <Text style={styles.primaryBtnText}>Sign In / Create Account</Text>
          </TouchableOpacity>
        </View>
      </ScrollView>
    );
  }

  return (
    <ScrollView style={[styles.container, { backgroundColor: theme.bg }]} contentContainerStyle={styles.content}>
      <View style={styles.topBar}>
        <Text style={[styles.pageTitle, { color: theme.textPrimary }]}>Profile & Settings</Text>
        {onClose && (
          <TouchableOpacity onPress={onClose} accessibilityLabel="Close profile">
            <Ionicons name="close" size={24} color={theme.textPrimary} />
          </TouchableOpacity>
        )}
      </View>

      {!!statusMsg && (
        <View style={[styles.banner, { backgroundColor: theme.accentSoft, borderColor: theme.accent }]}>
          <Text style={{ color: theme.textPrimary, fontSize: 13 }}>{statusMsg}</Text>
        </View>
      )}

      {/* Personal Details & Goals */}
      <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
        <Text style={[styles.cardTitle, { color: theme.textPrimary }]}>Personal Details & Goals</Text>
        <Text style={[styles.metaText, { color: theme.textSecondary }]}>
          {user?.email} · {user?.email_verified ? 'Email Verified' : 'Email Unverified'}
        </Text>
        <TextInput
          value={fullName}
          onChangeText={setFullName}
          placeholder="Full Name"
          placeholderTextColor={theme.textMuted}
          style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
        />
        <TextInput
          value={budget}
          onChangeText={setBudget}
          keyboardType="numeric"
          placeholder="Monthly Energy Budget (kWh)"
          placeholderTextColor={theme.textMuted}
          style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
        />
        <View style={styles.switchRow}>
          <Text style={{ color: theme.textPrimary }}>Dark Theme</Text>
          <Switch value={isDark} onValueChange={toggleTheme} />
        </View>
        <View style={styles.switchRow}>
          <Text style={{ color: theme.textPrimary }}>Anomaly Alerts</Text>
          <Switch
            value={!!notifPrefs.anomalies}
            onValueChange={v => setNotifPrefs(p => ({ ...p, anomalies: v }))}
          />
        </View>
        <TouchableOpacity onPress={handleSaveProfile} style={[styles.primaryBtn, { backgroundColor: theme.primary }]}>
          <Text style={styles.primaryBtnText}>Save Preferences</Text>
        </TouchableOpacity>
      </View>

      {/* Household Memberships */}
      <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
        <Text style={[styles.cardTitle, { color: theme.textPrimary }]}>Households</Text>
        {households.map(hh => (
          <TouchableOpacity
            key={hh.id}
            onPress={() => setActiveHouseholdId(hh.id)}
            style={[
              styles.rowItem,
              {
                borderColor: activeHousehold?.id === hh.id ? theme.primary : theme.cardBorder,
                backgroundColor: theme.inputBg,
              },
            ]}
          >
            <Text style={{ color: theme.textPrimary, fontWeight: '700' }}>{hh.name}</Text>
            <Text style={{ color: theme.primary, fontSize: 12, fontWeight: '700' }}>{hh.my_role?.toUpperCase()}</Text>
          </TouchableOpacity>
        ))}

        {activeHousehold && ['owner', 'admin'].includes(activeHousehold.my_role) && (
          <View style={{ marginTop: 12, gap: 8 }}>
            <Text style={[styles.subLabel, { color: theme.textSecondary }]}>Invite Member</Text>
            <TextInput
              value={inviteEmail}
              onChangeText={setInviteEmail}
              placeholder="Member email"
              autoCapitalize="none"
              placeholderTextColor={theme.textMuted}
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
            <View style={{ flexDirection: 'row', gap: 8 }}>
              {['member', 'viewer', 'admin'].map(r => (
                <TouchableOpacity
                  key={r}
                  onPress={() => setInviteRole(r)}
                  style={[styles.roleChip, { borderColor: inviteRole === r ? theme.primary : theme.cardBorder }]}
                >
                  <Text style={{ color: inviteRole === r ? theme.primary : theme.textSecondary, fontSize: 12 }}>{r}</Text>
                </TouchableOpacity>
              ))}
            </View>
            <TouchableOpacity onPress={handleInviteMember} style={[styles.secondaryBtn, { borderColor: theme.primary }]}>
              <Text style={{ color: theme.primary, fontWeight: '700' }}>Add Member</Text>
            </TouchableOpacity>
          </View>
        )}
      </View>

      {/* Electricity Connections */}
      {activeHousehold && (
        <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
          <Text style={[styles.cardTitle, { color: theme.textPrimary }]}>Electricity Connections</Text>
          {(activeHousehold.connections || []).map(conn => (
            <View key={conn.id} style={[styles.connBox, { borderColor: theme.cardBorder, backgroundColor: theme.inputBg }]}>
              <View style={styles.rowBetween}>
                <Text style={{ color: theme.textPrimary, fontWeight: '700' }}>{conn.discom || 'DISCOM'}</Text>
                <Text style={{ color: conn.verification_status === 'verified' ? theme.success : theme.warning, fontSize: 12, fontWeight: '700' }}>
                  {conn.verification_status.toUpperCase()}
                </Text>
              </View>
              <Text style={{ color: theme.textSecondary, fontSize: 12 }}>
                Account: {conn.consumer_account_masked || 'N/A'} · Meter: {conn.meter_id || conn.meter_number_masked || 'Unlinked'}
              </Text>
              {conn.verification_status !== 'verified' && (
                <View style={{ marginTop: 8, gap: 6 }}>
                  <TextInput
                    value={verifyProof}
                    onChangeText={setVerifyProof}
                    placeholder="Bill reference (min 6 chars) to verify"
                    placeholderTextColor={theme.textMuted}
                    style={[styles.input, { backgroundColor: theme.cardBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
                  />
                  <TouchableOpacity onPress={() => handleVerifyConn(conn.id)} style={[styles.secondaryBtn, { borderColor: theme.primary }]}>
                    <Text style={{ color: theme.primary, fontWeight: '700' }}>Verify Connection</Text>
                  </TouchableOpacity>
                </View>
              )}
              {conn.verification_status === 'verified' && !conn.meter_id && (
                <View style={{ marginTop: 8, gap: 6 }}>
                  <TextInput
                    value={meterInput}
                    onChangeText={setMeterInput}
                    placeholder="Meter ID to link"
                    placeholderTextColor={theme.textMuted}
                    style={[styles.input, { backgroundColor: theme.cardBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
                  />
                  <TouchableOpacity onPress={() => handleLinkMeter(conn.id)} style={[styles.secondaryBtn, { borderColor: theme.accent }]}>
                    <Text style={{ color: theme.accent, fontWeight: '700' }}>Associate Meter</Text>
                  </TouchableOpacity>
                </View>
              )}
            </View>
          ))}

          <Text style={[styles.subLabel, { color: theme.textSecondary, marginTop: 10 }]}>Add New Connection</Text>
          <TextInput
            value={newDiscom}
            onChangeText={setNewDiscom}
            placeholder="DISCOM (e.g. MSEDCL)"
            placeholderTextColor={theme.textMuted}
            style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
          />
          <TextInput
            value={newAccNo}
            onChangeText={setNewAccNo}
            placeholder="Consumer Account Number"
            placeholderTextColor={theme.textMuted}
            style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
          />
          <TouchableOpacity onPress={handleAddConnection} style={[styles.secondaryBtn, { borderColor: theme.primary }]}>
            <Text style={{ color: theme.primary, fontWeight: '700' }}>Add Connection</Text>
          </TouchableOpacity>
        </View>
      )}

      {/* Security, Sessions & Privacy */}
      <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
        <Text style={[styles.cardTitle, { color: theme.textPrimary }]}>Security, Sessions & Privacy</Text>
        <Text style={[styles.metaText, { color: theme.textSecondary }]}>Active Sessions: {sessions.filter(s => s.is_active).length}</Text>
        {sessions.slice(0, 3).map(s => (
          <View key={s.id} style={styles.rowBetween}>
            <Text style={{ color: theme.textSecondary, fontSize: 12 }}>{s.device_information} ({s.is_active ? 'Active' : 'Revoked'})</Text>
            {s.is_active && (
              <TouchableOpacity onPress={() => revokeSession(s.id).then(() => getSessions().then(r => setSessions(r.sessions || [])))}>
                <Text style={{ color: theme.danger, fontSize: 12, fontWeight: '700' }}>Revoke</Text>
              </TouchableOpacity>
            )}
          </View>
        ))}

        <View style={{ gap: 8, marginTop: 12 }}>
          <TouchableOpacity onPress={handleExport} style={[styles.secondaryBtn, { borderColor: theme.accent }]}>
            <Text style={{ color: theme.accent, fontWeight: '700' }}>Export My Data (JSON)</Text>
          </TouchableOpacity>
          {exportedPreview && (
            <Text style={{ color: theme.textMuted, fontSize: 11 }}>{exportedPreview}...</Text>
          )}
          <TouchableOpacity onPress={logout} style={[styles.secondaryBtn, { borderColor: theme.warning }]}>
            <Text style={{ color: theme.warning, fontWeight: '700' }}>Sign Out</Text>
          </TouchableOpacity>
          <TouchableOpacity onPress={handleDeleteAccount} style={[styles.secondaryBtn, { borderColor: theme.danger }]}>
            <Text style={{ color: theme.danger, fontWeight: '700' }}>Delete Account</Text>
          </TouchableOpacity>
        </View>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: 16, paddingBottom: 40 },
  topBar: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 },
  pageTitle: { fontSize: 22, fontWeight: '800' },
  banner: { padding: 10, borderRadius: 10, borderWidth: 1, marginBottom: 12 },
  card: { borderRadius: 14, borderWidth: 1, padding: 16, marginBottom: 14 },
  cardTitle: { fontSize: 16, fontWeight: '700', marginBottom: 10 },
  metaText: { fontSize: 12, marginBottom: 10 },
  subLabel: { fontSize: 12, fontWeight: '700', marginBottom: 4 },
  input: { borderWidth: 1, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 9, fontSize: 14, marginBottom: 8 },
  switchRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginVertical: 6 },
  primaryBtn: { borderRadius: 10, paddingVertical: 11, alignItems: 'center', marginTop: 8 },
  primaryBtnText: { color: '#FFFFFF', fontWeight: '700', fontSize: 14 },
  secondaryBtn: { borderWidth: 1, borderRadius: 10, paddingVertical: 10, alignItems: 'center' },
  rowItem: { flexDirection: 'row', justifyContent: 'space-between', padding: 12, borderRadius: 10, borderWidth: 1, marginBottom: 8 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginVertical: 4 },
  roleChip: { borderWidth: 1, borderRadius: 8, paddingHorizontal: 10, paddingVertical: 5 },
  connBox: { borderWidth: 1, borderRadius: 10, padding: 12, marginBottom: 8 },
});
