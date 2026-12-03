import React, { useState } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ScrollView,
  ActivityIndicator,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import { useAuth } from '../context/AuthContext';
import { forgotPassword, resetPassword, verifyEmail } from '../services/api';

export default function AuthScreen() {
  const { theme } = useTheme();
  const { login, register, enterDemoMode } = useAuth();

  const [mode, setMode] = useState('login'); // login | register | verify | forgot | reset
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [tokenInput, setTokenInput] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [infoMsg, setInfoMsg] = useState('');

  const handleSubmit = async () => {
    setErrorMsg('');
    setInfoMsg('');
    setBusy(true);
    try {
      if (mode === 'login') {
        await login(email.trim(), password);
      } else if (mode === 'register') {
        const res = await register(fullName.trim(), email.trim(), password);
        if (res.verification_token) {
          setTokenInput(res.verification_token);
          setInfoMsg('Account created! Verify your email below (token pre-filled in dev mode) or sign in.');
          setMode('verify');
        } else {
          setInfoMsg('Account created! Check your email for the verification link, then sign in.');
          setMode('login');
        }
      } else if (mode === 'verify') {
        await verifyEmail(tokenInput.trim());
        setInfoMsg('Email verified! You can now sign in.');
        setMode('login');
      } else if (mode === 'forgot') {
        const res = await forgotPassword(email.trim());
        if (res.reset_token) {
          setTokenInput(res.reset_token);
          setInfoMsg('Reset token issued (pre-filled for dev). Choose a new password.');
        } else {
          setInfoMsg('If your account exists, a reset token has been sent.');
        }
        setMode('reset');
      } else if (mode === 'reset') {
        await resetPassword(tokenInput.trim(), newPassword);
        setInfoMsg('Password updated! Please sign in.');
        setMode('login');
      }
    } catch (err) {
      setErrorMsg(err.message || 'Authentication request failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScrollView
      style={[styles.container, { backgroundColor: theme.bg }]}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    >
      <View style={styles.brandHeader}>
        <View style={[styles.logoBadge, { backgroundColor: theme.primaryLight, borderColor: theme.primaryBorder }]}>
          <Ionicons name="flash" size={28} color={theme.primary} />
        </View>
        <Text style={[styles.brandTitle, { color: theme.textPrimary }]}>BigBachat</Text>
        <Text style={[styles.brandSub, { color: theme.textSecondary }]}>
          Personalised Household Energy Intelligence
        </Text>
      </View>

      <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
        <View style={styles.tabRow}>
          <TouchableOpacity
            onPress={() => { setMode('login'); setErrorMsg(''); }}
            style={[styles.modeTab, mode === 'login' && { borderBottomColor: theme.primary, borderBottomWidth: 2 }]}
          >
            <Text style={[styles.modeTabText, { color: mode === 'login' ? theme.primary : theme.textSecondary }]}>
              Sign In
            </Text>
          </TouchableOpacity>
          <TouchableOpacity
            onPress={() => { setMode('register'); setErrorMsg(''); }}
            style={[styles.modeTab, mode === 'register' && { borderBottomColor: theme.primary, borderBottomWidth: 2 }]}
          >
            <Text style={[styles.modeTabText, { color: mode === 'register' ? theme.primary : theme.textSecondary }]}>
              Create Account
            </Text>
          </TouchableOpacity>
        </View>

        {!!errorMsg && (
          <View style={[styles.banner, { backgroundColor: theme.dangerBg, borderColor: theme.dangerBorder }]}>
            <Text style={[styles.bannerText, { color: theme.danger }]}>{errorMsg}</Text>
          </View>
        )}
        {!!infoMsg && (
          <View style={[styles.banner, { backgroundColor: theme.successBg, borderColor: theme.successBorder }]}>
            <Text style={[styles.bannerText, { color: theme.success }]}>{infoMsg}</Text>
          </View>
        )}

        {mode === 'register' && (
          <View style={styles.fieldGroup}>
            <Text style={[styles.label, { color: theme.textSecondary }]}>Full Name</Text>
            <TextInput
              value={fullName}
              onChangeText={setFullName}
              placeholder="e.g. Aarav Sharma"
              placeholderTextColor={theme.textMuted}
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
          </View>
        )}

        {(mode === 'login' || mode === 'register' || mode === 'forgot') && (
          <View style={styles.fieldGroup}>
            <Text style={[styles.label, { color: theme.textSecondary }]}>Email Address</Text>
            <TextInput
              value={email}
              onChangeText={setEmail}
              placeholder="you@example.com"
              placeholderTextColor={theme.textMuted}
              autoCapitalize="none"
              keyboardType="email-address"
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
          </View>
        )}

        {(mode === 'login' || mode === 'register') && (
          <View style={styles.fieldGroup}>
            <Text style={[styles.label, { color: theme.textSecondary }]}>Password</Text>
            <TextInput
              value={password}
              onChangeText={setPassword}
              placeholder="Minimum 8 characters"
              placeholderTextColor={theme.textMuted}
              secureTextEntry
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
          </View>
        )}

        {(mode === 'verify' || mode === 'reset') && (
          <View style={styles.fieldGroup}>
            <Text style={[styles.label, { color: theme.textSecondary }]}>
              {mode === 'verify' ? 'Email Verification Token' : 'Password Reset Token'}
            </Text>
            <TextInput
              value={tokenInput}
              onChangeText={setTokenInput}
              placeholder="Paste token"
              placeholderTextColor={theme.textMuted}
              autoCapitalize="none"
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
          </View>
        )}

        {mode === 'reset' && (
          <View style={styles.fieldGroup}>
            <Text style={[styles.label, { color: theme.textSecondary }]}>New Password</Text>
            <TextInput
              value={newPassword}
              onChangeText={setNewPassword}
              placeholder="Minimum 8 characters"
              placeholderTextColor={theme.textMuted}
              secureTextEntry
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
          </View>
        )}

        <TouchableOpacity
          onPress={handleSubmit}
          disabled={busy}
          style={[styles.primaryBtn, { backgroundColor: theme.primary, opacity: busy ? 0.7 : 1 }]}
        >
          {busy ? (
            <ActivityIndicator color="#FFFFFF" />
          ) : (
            <Text style={styles.primaryBtnText}>
              {mode === 'login'
                ? 'Sign In'
                : mode === 'register'
                ? 'Create Account'
                : mode === 'verify'
                ? 'Verify Email'
                : mode === 'forgot'
                ? 'Send Reset Link'
                : 'Reset Password'}
            </Text>
          )}
        </TouchableOpacity>

        {mode === 'login' && (
          <TouchableOpacity onPress={() => setMode('forgot')} style={styles.linkBtn}>
            <Text style={[styles.linkText, { color: theme.accent }]}>Forgot password?</Text>
          </TouchableOpacity>
        )}

        {mode !== 'login' && mode !== 'register' && (
          <TouchableOpacity onPress={() => setMode('login')} style={styles.linkBtn}>
            <Text style={[styles.linkText, { color: theme.textSecondary }]}>Back to Sign In</Text>
          </TouchableOpacity>
        )}
      </View>

      <TouchableOpacity
        onPress={enterDemoMode}
        style={[styles.demoBtn, { borderColor: theme.cardBorder, backgroundColor: theme.cardBg }]}
      >
        <Ionicons name="sparkles-outline" size={18} color={theme.accent} />
        <Text style={[styles.demoBtnText, { color: theme.textPrimary }]}>
          Explore Isolated Demo Mode
        </Text>
      </TouchableOpacity>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: 20, paddingTop: 48, paddingBottom: 40, maxWidth: 460, width: '100%', alignSelf: 'center' },
  brandHeader: { alignItems: 'center', marginBottom: 24 },
  logoBadge: { width: 56, height: 56, borderRadius: 16, borderWidth: 1, alignItems: 'center', justifyContent: 'center', marginBottom: 12 },
  brandTitle: { fontSize: 26, fontWeight: '800', letterSpacing: -0.5 },
  brandSub: { fontSize: 13, marginTop: 4, textAlign: 'center' },
  card: { borderRadius: 16, borderWidth: 1, padding: 20 },
  tabRow: { flexDirection: 'row', marginBottom: 16 },
  modeTab: { flex: 1, paddingVertical: 10, alignItems: 'center' },
  modeTabText: { fontSize: 15, fontWeight: '700' },
  banner: { padding: 10, borderRadius: 10, borderWidth: 1, marginBottom: 14 },
  bannerText: { fontSize: 13, fontWeight: '500' },
  fieldGroup: { marginBottom: 14 },
  label: { fontSize: 12, fontWeight: '600', marginBottom: 6 },
  input: { borderWidth: 1, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, fontSize: 14 },
  primaryBtn: { borderRadius: 10, paddingVertical: 13, alignItems: 'center', marginTop: 6 },
  primaryBtnText: { color: '#FFFFFF', fontSize: 15, fontWeight: '700' },
  linkBtn: { alignItems: 'center', marginTop: 12 },
  linkText: { fontSize: 13, fontWeight: '600' },
  demoBtn: { marginTop: 16, borderRadius: 12, borderWidth: 1, paddingVertical: 12, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8 },
  demoBtnText: { fontSize: 14, fontWeight: '600' },
});
