import React, { useEffect, useState } from 'react';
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
import {
  createHousehold,
  getDiscoms,
  submitOnboardingStep,
} from '../services/api';

const STEPS = [
  { step: 1, title: 'Personal Profile', subtitle: 'Confirm how we should address you.', optional: false },
  { step: 2, title: 'Create Household', subtitle: 'Name your home or apartment.', optional: false },
  { step: 3, title: 'Location & Timezone', subtitle: 'Used for accurate weather & ToD tariff windows.', optional: true },
  { step: 4, title: 'DISCOM Provider', subtitle: 'Select your electricity distribution company.', optional: true },
  { step: 5, title: 'Connection Details', subtitle: 'Optional consumer account & meter number (encrypted at rest).', optional: true },
  { step: 6, title: 'Smart Meter or Manual Mode', subtitle: 'No smart meter? Manual bill tracking works out of the box.', optional: true },
  { step: 7, title: 'Monthly Energy Budget', subtitle: 'Set your monthly target in kWh.', optional: true },
  { step: 8, title: 'Energy-Saving Goals', subtitle: 'Choose your focus areas.', optional: true },
];

export default function OnboardingScreen({ onComplete }) {
  const { theme } = useTheme();
  const { user, activeHousehold, refreshProfile } = useAuth();

  const [step, setStep] = useState(activeHousehold?.onboarding_step || 1);
  const [householdId, setHouseholdId] = useState(activeHousehold?.id || null);
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [hhName, setHhName] = useState(activeHousehold?.name || 'My Home');
  const [city, setCity] = useState(activeHousehold?.city || 'Mathura');
  const [stateName, setStateName] = useState(activeHousehold?.state || 'Uttar Pradesh');
  const [postalCode, setPostalCode] = useState(activeHousehold?.postal_code || '281001');
  const [discom, setDiscom] = useState('MSEDCL');
  const [discoms, setDiscoms] = useState([]);
  const [accountNumber, setAccountNumber] = useState('');
  const [meterNumber, setMeterNumber] = useState('');
  const [manualMode, setManualMode] = useState(true);
  const [budgetKwh, setBudgetKwh] = useState('250');
  const [targetReductionPct, setTargetReductionPct] = useState('10');
  const [solarInterest, setSolarInterest] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    getDiscoms().then(res => setDiscoms(res.discoms || [])).catch(() => {});
  }, []);

  const currentMeta = STEPS[step - 1] || STEPS[0];

  const handleNext = async (skipped = false) => {
    setError('');
    setBusy(true);
    try {
      let hhId = householdId;
      if (step === 2 && !hhId) {
        const created = await createHousehold({
          name: hhName.trim() || 'My Home',
          city: city.trim(),
          state: stateName.trim(),
          postal_code: postalCode.trim(),
          manual_mode: manualMode,
        });
        hhId = created.id;
        setHouseholdId(hhId);
      }

      if (hhId) {
        const dataMap = {
          1: { full_name: fullName },
          2: { name: hhName },
          3: { city, state: stateName, postal_code: postalCode, timezone: 'Asia/Kolkata' },
          4: { discom },
          5: { discom, consumer_account_number: accountNumber || undefined, meter_number: meterNumber || undefined },
          6: { manual_mode: manualMode },
          7: { monthly_energy_budget: parseFloat(budgetKwh) || 250 },
          8: { energy_goals: { target_reduction_pct: parseInt(targetReductionPct, 10) || 10, solar_interest: solarInterest } },
        };
        await submitOnboardingStep(hhId, {
          step,
          skipped,
          data: skipped ? null : dataMap[step],
        });
      }

      if (step >= 8) {
        await refreshProfile();
        onComplete?.();
      } else {
        setStep(step + 1);
      }
    } catch (err) {
      setError(err.message || 'Could not save onboarding step.');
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
      <View style={styles.progressHeader}>
        <Text style={[styles.stepCounter, { color: theme.primary }]}>
          Step {step} of 8
        </Text>
        <View style={[styles.progressTrack, { backgroundColor: theme.cardBorder }]}>
          <View style={[styles.progressFill, { backgroundColor: theme.primary, width: `${(step / 8) * 100}%` }]} />
        </View>
      </View>

      <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
        <Text style={[styles.title, { color: theme.textPrimary }]}>{currentMeta.title}</Text>
        <Text style={[styles.subtitle, { color: theme.textSecondary }]}>{currentMeta.subtitle}</Text>

        {!!error && (
          <View style={[styles.errBox, { backgroundColor: theme.dangerBg, borderColor: theme.dangerBorder }]}>
            <Text style={{ color: theme.danger, fontSize: 13 }}>{error}</Text>
          </View>
        )}

        {step === 1 && (
          <TextInput
            value={fullName}
            onChangeText={setFullName}
            placeholder="Your full name"
            placeholderTextColor={theme.textMuted}
            style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
          />
        )}

        {step === 2 && (
          <TextInput
            value={hhName}
            onChangeText={setHhName}
            placeholder="Household name (e.g. Sharma Residence)"
            placeholderTextColor={theme.textMuted}
            style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
          />
        )}

        {step === 3 && (
          <View style={{ gap: 10 }}>
            <TextInput
              value={city}
              onChangeText={setCity}
              placeholder="City"
              placeholderTextColor={theme.textMuted}
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
            <TextInput
              value={stateName}
              onChangeText={setStateName}
              placeholder="State"
              placeholderTextColor={theme.textMuted}
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
            <TextInput
              value={postalCode}
              onChangeText={setPostalCode}
              placeholder="PIN Code"
              placeholderTextColor={theme.textMuted}
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
          </View>
        )}

        {step === 4 && (
          <View style={styles.chipWrap}>
            {(discoms.length ? discoms : [{ id: 'MSEDCL', name: 'MSEDCL' }, { id: 'UPPCL', name: 'UPPCL' }, { id: 'BESCOM', name: 'BESCOM' }]).map(d => (
              <TouchableOpacity
                key={d.id}
                onPress={() => setDiscom(d.id)}
                style={[
                  styles.chip,
                  {
                    backgroundColor: discom === d.id ? theme.primaryLight : theme.inputBg,
                    borderColor: discom === d.id ? theme.primary : theme.inputBorder,
                  },
                ]}
              >
                <Text style={{ color: discom === d.id ? theme.primary : theme.textPrimary, fontWeight: '600', fontSize: 13 }}>
                  {d.name}
                </Text>
              </TouchableOpacity>
            ))}
          </View>
        )}

        {step === 5 && (
          <View style={{ gap: 10 }}>
            <TextInput
              value={accountNumber}
              onChangeText={setAccountNumber}
              placeholder="Consumer Account Number (encrypted at rest)"
              placeholderTextColor={theme.textMuted}
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
            <TextInput
              value={meterNumber}
              onChangeText={setMeterNumber}
              placeholder="Meter Number (optional)"
              placeholderTextColor={theme.textMuted}
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
            <Text style={{ color: theme.textMuted, fontSize: 12 }}>
              We never collect utility portal passwords. Verification is completed separately via bill reference.
            </Text>
          </View>
        )}

        {step === 6 && (
          <View style={{ gap: 10 }}>
            <TouchableOpacity
              onPress={() => setManualMode(true)}
              style={[styles.optionCard, { borderColor: manualMode ? theme.primary : theme.cardBorder, backgroundColor: theme.inputBg }]}
            >
              <Ionicons name="document-text-outline" size={20} color={theme.primary} />
              <View style={{ flex: 1 }}>
                <Text style={[styles.optTitle, { color: theme.textPrimary }]}>Manual Bill & Consumption Mode</Text>
                <Text style={{ color: theme.textSecondary, fontSize: 12 }}>Use all insights, bill estimator & Energy Coach without smart meter hardware.</Text>
              </View>
            </TouchableOpacity>
            <TouchableOpacity
              onPress={() => setManualMode(false)}
              style={[styles.optionCard, { borderColor: !manualMode ? theme.primary : theme.cardBorder, backgroundColor: theme.inputBg }]}
            >
              <Ionicons name="hardware-chip-outline" size={20} color={theme.accent} />
              <View style={{ flex: 1 }}>
                <Text style={[styles.optTitle, { color: theme.textPrimary }]}>Link Smart Meter</Text>
                <Text style={{ color: theme.textSecondary, fontSize: 12 }}>Associate a verified meter in Profile & Connections.</Text>
              </View>
            </TouchableOpacity>
          </View>
        )}

        {step === 7 && (
          <TextInput
            value={budgetKwh}
            onChangeText={setBudgetKwh}
            keyboardType="numeric"
            placeholder="Monthly budget (kWh), e.g. 250"
            placeholderTextColor={theme.textMuted}
            style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
          />
        )}

        {step === 8 && (
          <View style={{ gap: 12 }}>
            <TextInput
              value={targetReductionPct}
              onChangeText={setTargetReductionPct}
              keyboardType="numeric"
              placeholder="Target reduction % (e.g. 10)"
              placeholderTextColor={theme.textMuted}
              style={[styles.input, { backgroundColor: theme.inputBg, borderColor: theme.inputBorder, color: theme.textPrimary }]}
            />
            <TouchableOpacity
              onPress={() => setSolarInterest(!solarInterest)}
              style={[styles.optionCard, { borderColor: solarInterest ? theme.primary : theme.cardBorder, backgroundColor: theme.inputBg }]}
            >
              <Ionicons name={solarInterest ? 'checkbox' : 'square-outline'} size={20} color={theme.primary} />
              <Text style={{ color: theme.textPrimary, fontWeight: '600' }}>Interested in Solar Prosumer Insights</Text>
            </TouchableOpacity>
          </View>
        )}

        <View style={styles.actionsRow}>
          {currentMeta.optional && (
            <TouchableOpacity
              onPress={() => handleNext(true)}
              disabled={busy}
              style={[styles.skipBtn, { borderColor: theme.cardBorder }]}
            >
              <Text style={[styles.skipText, { color: theme.textSecondary }]}>Skip for now</Text>
            </TouchableOpacity>
          )}
          <TouchableOpacity
            onPress={() => handleNext(false)}
            disabled={busy}
            style={[styles.nextBtn, { backgroundColor: theme.primary, flex: 1 }]}
          >
            {busy ? (
              <ActivityIndicator color="#FFFFFF" />
            ) : (
              <Text style={styles.nextText}>{step === 8 ? 'Finish Setup' : 'Continue'}</Text>
            )}
          </TouchableOpacity>
        </View>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: 20, paddingTop: 40, maxWidth: 520, width: '100%', alignSelf: 'center' },
  progressHeader: { marginBottom: 20 },
  stepCounter: { fontSize: 13, fontWeight: '700', marginBottom: 8 },
  progressTrack: { height: 6, borderRadius: 4, overflow: 'hidden' },
  progressFill: { height: 6, borderRadius: 4 },
  card: { borderRadius: 16, borderWidth: 1, padding: 20 },
  title: { fontSize: 22, fontWeight: '800', marginBottom: 6 },
  subtitle: { fontSize: 14, marginBottom: 18 },
  errBox: { padding: 10, borderRadius: 8, borderWidth: 1, marginBottom: 12 },
  input: { borderWidth: 1, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 11, fontSize: 14 },
  chipWrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { paddingHorizontal: 12, paddingVertical: 8, borderRadius: 10, borderWidth: 1 },
  optionCard: { flexDirection: 'row', alignItems: 'center', gap: 12, padding: 14, borderRadius: 12, borderWidth: 1 },
  optTitle: { fontSize: 14, fontWeight: '700', marginBottom: 2 },
  actionsRow: { flexDirection: 'row', gap: 10, marginTop: 22 },
  skipBtn: { borderWidth: 1, borderRadius: 10, paddingHorizontal: 16, paddingVertical: 12, justifyContent: 'center' },
  skipText: { fontSize: 14, fontWeight: '600' },
  nextBtn: { borderRadius: 10, paddingVertical: 13, alignItems: 'center', justifyContent: 'center' },
  nextText: { color: '#FFFFFF', fontSize: 15, fontWeight: '700' },
});
