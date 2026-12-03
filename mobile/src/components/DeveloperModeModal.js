import React, { useEffect, useState, useCallback, useMemo } from 'react';
import {
  Modal,
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  ScrollView,
  TextInput,
  ActivityIndicator,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import AppBackground from './AppBackground';
import {
  devConfigureAppliance,
  devGenerateTelemetry,
  devRandomizeAppliances,
  devSimulateQuestScenario,
  devToggleAppliance,
  getAppliancesState,
} from '../services/api';

const TABS = [
  { id: 'grid', label: 'Grid Control', icon: 'grid-outline' },
  { id: 'telemetry', label: 'Reading & ML', icon: 'analytics-outline' },
  { id: 'quests', label: 'Quest Tester', icon: 'trophy-outline' },
];

const CATEGORIES = [
  { id: 'all', label: 'All' },
  { id: 'cooling', label: 'Cooling' },
  { id: 'lighting', label: 'Lights' },
  { id: 'kitchen', label: 'Kitchen' },
  { id: 'heavy', label: 'Heavy' },
  { id: 'electronics', label: 'Tech' },
  { id: 'laundry', label: 'Laundry' },
];

const SCENARIOS = [
  { id: 'realistic', label: 'Randomize' },
  { id: 'morning', label: 'Morning' },
  { id: 'afternoon', label: 'Afternoon' },
  { id: 'evening_peak', label: 'Evening Peak' },
  { id: 'night', label: 'Night' },
  { id: 'all_off', label: 'All Off' },
];

const QUICK_READINGS = ['0.25', '0.65', '1.65', '2.45', '4.20'];

export default function DeveloperModeModal({
  visible,
  onClose,
  householdId = 'HH-001',
  meterId = 'MTR-001',
  onDataChanged,
}) {
  const { theme } = useTheme();
  const [activeTab, setActiveTab] = useState('grid');
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [loading, setLoading] = useState(false);
  const [devState, setDevState] = useState(null);
  const [customAggKw, setCustomAggKw] = useState('');
  const [selectedQuest, setSelectedQuest] = useState('ac_shutdown');
  const [simResult, setSimResult] = useState(null);
  const [statusMsg, setStatusMsg] = useState('');

  const loadDevState = useCallback(async () => {
    setLoading(true);
    try {
      const res = await getAppliancesState(householdId, meterId, 'developer');
      setDevState(res);
    } catch (err) {
      setStatusMsg(`Load failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, [householdId, meterId]);

  useEffect(() => {
    if (visible) loadDevState();
  }, [visible, loadDevState]);

  const appliances = devState?.appliances || [];

  const filteredAppliances = useMemo(() => {
    if (selectedCategory === 'all') return appliances;
    return appliances.filter(a => (a.category || 'general') === selectedCategory);
  }, [appliances, selectedCategory]);

  const simTotalKw = useMemo(
    () => appliances.reduce((sum, a) => sum + Number(a.power_kw || 0), 0),
    [appliances]
  );

  const mlInferredKw = useMemo(
    () =>
      appliances.reduce(
        (sum, a) => sum + Number(a.nilm_prediction?.estimated_kw || 0),
        0
      ),
    [appliances]
  );

  const activeCountTotal = useMemo(
    () => appliances.filter(a => a.state === 'ON').length,
    [appliances]
  );

  const handleToggleCell = async (app) => {
    const nextState = app.state === 'ON' ? 'OFF' : 'ON';
    try {
      await devToggleAppliance({
        household_id: householdId,
        meter_id: meterId,
        appliance_id: app.appliance_id,
        target_state: nextState,
      });
      setStatusMsg(`${app.name} -> ${nextState}`);
      await loadDevState();
      onDataChanged?.();
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleStepCount = async (app, delta) => {
    const qty = app.quantity || 1;
    const curr = app.active_count != null ? app.active_count : (app.state === 'ON' ? 1 : 0);
    const nextCnt = Math.max(0, Math.min(qty, curr + delta));
    if (nextCnt === curr) return;
    try {
      await devToggleAppliance({
        household_id: householdId,
        meter_id: meterId,
        appliance_id: app.appliance_id,
        target_state: nextCnt > 0 ? 'ON' : 'OFF',
        active_count: nextCnt,
      });
      setStatusMsg(`${app.name}: ${nextCnt}/${qty} ON`);
      await loadDevState();
      onDataChanged?.();
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleToggleSmartPlug = async (app) => {
    try {
      await devConfigureAppliance({
        household_id: householdId,
        meter_id: meterId,
        appliance_id: app.appliance_id,
        has_smart_plug: !app.has_smart_plug,
      });
      setStatusMsg(`${app.name}: Smart Plug ${!app.has_smart_plug ? 'ON (Observed)' : 'OFF (ML)'}`);
      await loadDevState();
      onDataChanged?.();
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleToggleBlock = async (app) => {
    try {
      await devConfigureAppliance({
        household_id: householdId,
        meter_id: meterId,
        appliance_id: app.appliance_id,
        is_blocked: !app.is_blocked,
      });
      setStatusMsg(`${app.name}: ${!app.is_blocked ? 'Blocked from Randomizer' : 'Unblocked'}`);
      await loadDevState();
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleRandomize = async (scenario = 'realistic') => {
    setLoading(true);
    try {
      const res = await devRandomizeAppliances({
        household_id: householdId,
        meter_id: meterId,
        scenario,
      });
      setStatusMsg(`Scenario "${scenario}" applied (${Number(res.aggregate_kw || 0).toFixed(2)} kW)`);
      if (res.developer_view) {
        setDevState(res.developer_view);
      } else {
        await loadDevState();
      }
      onDataChanged?.();
    } catch (err) {
      setStatusMsg(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleEmitTelemetry = async (overrideVal) => {
    try {
      const raw = overrideVal !== undefined ? overrideVal : customAggKw;
      const parsed = String(raw).trim() ? parseFloat(raw) : null;
      const res = await devGenerateTelemetry({
        household_id: householdId,
        meter_id: meterId,
        aggregate_kw: Number.isFinite(parsed) ? parsed : null,
      });
      setStatusMsg(`Reading ${res.aggregate_kw} kW emitted · ML NILM updated`);
      await loadDevState();
      onDataChanged?.();
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const handleSimulateQuest = async (scenario) => {
    setLoading(true);
    try {
      const res = await devSimulateQuestScenario({
        household_id: householdId,
        meter_id: meterId,
        quest_id: selectedQuest,
        scenario,
      });
      setSimResult(res);
      setStatusMsg(`Simulated ${selectedQuest} -> ${res.claim?.status}`);
      await loadDevState();
      onDataChanged?.();
    } catch (err) {
      setStatusMsg(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal visible={visible} animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose}>
      <AppBackground style={styles.container}>
        {/* Header */}
        <View style={[styles.header, { borderBottomColor: theme.cardBorder }]}>
          <View style={{ flex: 1 }}>
            <Text style={[styles.title, { color: theme.textPrimary }]}>Dev &amp; Simulation Studio</Text>
            <Text style={[styles.subtitle, { color: theme.textMuted }]}>
              {householdId} · {meterId} · {devState?.nilm_method || 'ML NILM v2'}
            </Text>
          </View>
          <TouchableOpacity onPress={onClose} style={styles.closeBtn}>
            <Ionicons name="close" size={24} color={theme.textPrimary} />
          </TouchableOpacity>
        </View>

        {/* Sticky Telemetry & Quick Action Bar */}
        <View style={[styles.summaryBar, { backgroundColor: theme.cardBg, borderBottomColor: theme.cardBorder }]}>
          <View style={styles.summaryMetrics}>
            <View style={styles.metricBox}>
              <Text style={[styles.metricLabel, { color: theme.textMuted }]}>Simulated</Text>
              <Text style={[styles.metricValue, { color: theme.textPrimary }]}>
                {simTotalKw.toFixed(2)} kW
              </Text>
            </View>
            <View style={styles.metricBox}>
              <Text style={[styles.metricLabel, { color: theme.textMuted }]}>ML Inferred</Text>
              <Text style={[styles.metricValue, { color: theme.primary }]}>
                {mlInferredKw.toFixed(2)} kW
              </Text>
            </View>
            <View style={styles.metricBox}>
              <Text style={[styles.metricLabel, { color: theme.textMuted }]}>Active</Text>
              <Text style={[styles.metricValue, { color: theme.success }]}>
                {activeCountTotal}/{appliances.length}
              </Text>
            </View>
          </View>

          <View style={styles.quickActions}>
            <TouchableOpacity
              onPress={() => handleRandomize('realistic')}
              style={[styles.randBtn, { backgroundColor: theme.primary }]}
              activeOpacity={0.8}
            >
              <Ionicons name="shuffle-outline" size={14} color="#FFFFFF" />
              <Text style={styles.randBtnText}>Randomize</Text>
            </TouchableOpacity>
            <TouchableOpacity
              onPress={() => handleRandomize('all_off')}
              style={[styles.clearBtn, { borderColor: theme.cardBorder, backgroundColor: theme.cardHover }]}
              activeOpacity={0.8}
            >
              <Text style={[styles.clearBtnText, { color: theme.textSecondary }]}>All Off</Text>
            </TouchableOpacity>
          </View>
        </View>

        {/* 3-Tab Navigation Bar */}
        <View style={[styles.tabBar, { backgroundColor: theme.cardBg, borderBottomColor: theme.cardBorder }]}>
          {TABS.map(tab => {
            const active = activeTab === tab.id;
            return (
              <TouchableOpacity
                key={tab.id}
                onPress={() => setActiveTab(tab.id)}
                style={[
                  styles.tabItem,
                  active && { borderBottomColor: theme.primary, borderBottomWidth: 2 },
                ]}
              >
                <Ionicons
                  name={tab.icon}
                  size={15}
                  color={active ? theme.primary : theme.textMuted}
                />
                <Text
                  style={[
                    styles.tabLabel,
                    { color: active ? theme.primary : theme.textSecondary },
                  ]}
                >
                  {tab.label}
                </Text>
              </TouchableOpacity>
            );
          })}
        </View>

        {statusMsg ? (
          <View style={[styles.statusBanner, { backgroundColor: theme.primaryLight }]}>
            <Text style={[styles.statusText, { color: theme.primary }]} numberOfLines={1}>
              {statusMsg}
            </Text>
          </View>
        ) : null}

        <ScrollView style={{ flex: 1 }} contentContainerStyle={styles.content}>
          {loading && !devState ? (
            <ActivityIndicator size="small" color={theme.primary} />
          ) : null}

          {/* TAB 1: GRID CONTROL */}
          {activeTab === 'grid' && (
            <>
              {/* Scenario Presets */}
              <Text style={[styles.sectionLabel, { color: theme.textSecondary }]}>
                SCENARIO PRESETS
              </Text>
              <ScrollView
                horizontal
                showsHorizontalScrollIndicator={false}
                contentContainerStyle={styles.chipScroll}
              >
                {SCENARIOS.map(sc => (
                  <TouchableOpacity
                    key={sc.id}
                    onPress={() => handleRandomize(sc.id)}
                    style={[
                      styles.presetChip,
                      { backgroundColor: theme.cardBg, borderColor: theme.cardBorder },
                    ]}
                  >
                    <Text style={[styles.presetText, { color: theme.textPrimary }]}>{sc.label}</Text>
                  </TouchableOpacity>
                ))}
              </ScrollView>

              {/* Category Filters */}
              <ScrollView
                horizontal
                showsHorizontalScrollIndicator={false}
                contentContainerStyle={styles.chipScroll}
              >
                {CATEGORIES.map(cat => {
                  const active = selectedCategory === cat.id;
                  return (
                    <TouchableOpacity
                      key={cat.id}
                      onPress={() => setSelectedCategory(cat.id)}
                      style={[
                        styles.filterChip,
                        {
                          backgroundColor: active ? theme.primaryLight : 'transparent',
                          borderColor: active ? theme.primary : theme.cardBorder,
                        },
                      ]}
                    >
                      <Text style={[styles.filterText, { color: active ? theme.primary : theme.textSecondary }]}>
                        {cat.label}
                      </Text>
                    </TouchableOpacity>
                  );
                })}
              </ScrollView>

              <Text style={[styles.hintText, { color: theme.textMuted }]}>
                Tap a cell to toggle ON (green) / OFF (blank). Use +/- for multi-unit devices or lock to block from randomizer.
              </Text>

              {/* Interactive 2-Column Appliance Grid */}
              <View style={styles.grid}>
                {filteredAppliances.map(app => {
                  const isOn = app.state === 'ON';
                  const qty = app.quantity || 1;
                  const activeCnt = app.active_count != null ? app.active_count : (isOn ? 1 : 0);

                  return (
                    <TouchableOpacity
                      key={app.appliance_id}
                      onPress={() => handleToggleCell(app)}
                      activeOpacity={0.8}
                      style={[
                        styles.cell,
                        {
                          backgroundColor: isOn ? theme.successBg : 'transparent',
                          borderColor: isOn ? (theme.successBorder || theme.success) : theme.cardBorder,
                        },
                      ]}
                    >
                      {/* Top row: Icon + Lock & Smart Plug */}
                      <View style={styles.cellTop}>
                        <View
                          style={[
                            styles.iconWrap,
                            { backgroundColor: isOn ? theme.success : theme.cardHover },
                          ]}
                        >
                          <Ionicons
                            name={app.icon || 'flash-outline'}
                            size={15}
                            color={isOn ? '#FFFFFF' : theme.textMuted}
                          />
                        </View>

                        <View style={styles.miniActions}>
                          <TouchableOpacity
                            onPress={() => handleToggleSmartPlug(app)}
                            style={[
                              styles.miniIconBtn,
                              {
                                backgroundColor: app.has_smart_plug ? theme.primaryLight : theme.cardHover,
                              },
                            ]}
                            hitSlop={{ top: 6, bottom: 6, left: 6, right: 6 }}
                          >
                            <Ionicons
                              name="hardware-chip-outline"
                              size={12}
                              color={app.has_smart_plug ? theme.primary : theme.textMuted}
                            />
                          </TouchableOpacity>
                          <TouchableOpacity
                            onPress={() => handleToggleBlock(app)}
                            style={[
                              styles.miniIconBtn,
                              {
                                backgroundColor: app.is_blocked ? theme.warningBg : theme.cardHover,
                              },
                            ]}
                            hitSlop={{ top: 6, bottom: 6, left: 6, right: 6 }}
                          >
                            <Ionicons
                              name={app.is_blocked ? 'lock-closed' : 'lock-open-outline'}
                              size={12}
                              color={app.is_blocked ? theme.warning : theme.textMuted}
                            />
                          </TouchableOpacity>
                        </View>
                      </View>

                      <Text style={[styles.cellName, { color: theme.textPrimary }]} numberOfLines={1}>
                        {app.name}
                      </Text>

                      <View style={styles.cellMetaRow}>
                        <Text style={[styles.cellKw, { color: isOn ? theme.success : theme.textMuted }]}>
                          {Number(app.power_kw || 0).toFixed(2)} kW
                        </Text>
                        <Text style={[styles.cellRated, { color: theme.textMuted }]}>
                          ({app.rated_kw}kW ea)
                        </Text>
                      </View>

                      {/* Multi-unit stepper or ON/OFF pill */}
                      {qty > 1 ? (
                        <View style={styles.stepperRow}>
                          <TouchableOpacity
                            onPress={() => handleStepCount(app, -1)}
                            style={[styles.stepBtn, { borderColor: theme.cardBorder, backgroundColor: theme.cardBg }]}
                          >
                            <Text style={[styles.stepBtnText, { color: theme.textPrimary }]}>-</Text>
                          </TouchableOpacity>
                          <Text style={[styles.stepCountText, { color: isOn ? theme.success : theme.textSecondary }]}>
                            {activeCnt}/{qty} ON
                          </Text>
                          <TouchableOpacity
                            onPress={() => handleStepCount(app, 1)}
                            style={[styles.stepBtn, { borderColor: theme.cardBorder, backgroundColor: theme.cardBg }]}
                          >
                            <Text style={[styles.stepBtnText, { color: theme.textPrimary }]}>+</Text>
                          </TouchableOpacity>
                        </View>
                      ) : (
                        <View style={styles.singleStateRow}>
                          <View
                            style={[
                              styles.statePill,
                              { backgroundColor: isOn ? theme.success : theme.cardHover },
                            ]}
                          >
                            <Text style={[styles.statePillText, { color: isOn ? '#FFFFFF' : theme.textMuted }]}>
                              {app.state}
                            </Text>
                          </View>
                          {app.is_blocked && (
                            <Text style={[styles.blockedText, { color: theme.warning }]}>Blocked</Text>
                          )}
                        </View>
                      )}
                    </TouchableOpacity>
                  );
                })}
              </View>
            </>
          )}

          {/* TAB 2: READING & ML DISAGGREGATION */}
          {activeTab === 'telemetry' && (
            <>
              <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
                <Text style={[styles.sectionLabel, { color: theme.textSecondary }]}>
                  TEST RAW METER READING (ML NILM)
                </Text>
                <Text style={[styles.hintText, { color: theme.textMuted }]}>
                  Enter any aggregate kW reading (or tap a preset) to see our trained RandomForest ML model infer which appliances are ON.
                </Text>

                <View style={styles.inputRow}>
                  <TextInput
                    value={customAggKw}
                    onChangeText={setCustomAggKw}
                    placeholder="e.g. 1.85 kW (blank = sum active)"
                    placeholderTextColor={theme.textMuted}
                    keyboardType="decimal-pad"
                    style={[styles.input, { color: theme.textPrimary, borderColor: theme.cardBorder }]}
                  />
                  <TouchableOpacity
                    onPress={() => handleEmitTelemetry()}
                    style={[styles.primaryBtn, { backgroundColor: theme.primary }]}
                  >
                    <Text style={styles.primaryBtnText}>Run ML</Text>
                  </TouchableOpacity>
                </View>

                <View style={styles.quickReadingRow}>
                  {QUICK_READINGS.map(val => (
                    <TouchableOpacity
                      key={val}
                      onPress={() => {
                        setCustomAggKw(val);
                        handleEmitTelemetry(val);
                      }}
                      style={[styles.quickChip, { borderColor: theme.cardBorder, backgroundColor: theme.cardHover }]}
                    >
                      <Text style={[styles.quickChipText, { color: theme.primary }]}>{val} kW</Text>
                    </TouchableOpacity>
                  ))}
                </View>
              </View>

              <Text style={[styles.sectionLabel, { color: theme.textSecondary }]}>
                ACTUAL VS ML NILM PREDICTION
              </Text>
              <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
                {appliances.map(app => {
                  const nilm = app.nilm_prediction;
                  const predOn = nilm?.estimated_state === 'ON';
                  const predCnt = nilm?.estimated_active_count ?? (predOn ? 1 : 0);
                  const qty = app.quantity || 1;
                  const confPct = Math.round((nilm?.confidence || 0) * 100);
                  return (
                    <View
                      key={app.appliance_id}
                      style={[styles.compareRow, { borderBottomColor: theme.cardBorder }]}
                    >
                      <View style={{ flex: 1 }}>
                        <Text style={[styles.compareName, { color: theme.textPrimary }]}>{app.name}</Text>
                        <Text style={[styles.compareMeta, { color: theme.textMuted }]}>
                          Sim: {qty > 1 ? `${app.active_count}/${qty}` : app.state} ({Number(app.power_kw).toFixed(2)} kW)
                        </Text>
                      </View>
                      <View
                        style={[
                          styles.predBadge,
                          { backgroundColor: predOn ? theme.successBg : theme.cardHover },
                        ]}
                      >
                        <Text
                          style={[
                            styles.predText,
                            { color: predOn ? theme.success : theme.textMuted },
                          ]}
                        >
                          ML: {qty > 1 ? `${predCnt}/${qty}` : (nilm?.estimated_state || 'OFF')} ({confPct}%)
                        </Text>
                      </View>
                    </View>
                  );
                })}
              </View>
            </>
          )}

          {/* TAB 3: QUEST TESTER */}
          {activeTab === 'quests' && (
            <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
              <Text style={[styles.sectionLabel, { color: theme.textSecondary }]}>
                QUEST VALIDATION SCENARIO SIMULATOR
              </Text>
              <View style={styles.chipWrap}>
                {['ac_shutdown', 'geyser_shutdown', 'consumption_reduction', 'off_peak_usage'].map(q => (
                  <TouchableOpacity
                    key={q}
                    onPress={() => setSelectedQuest(q)}
                    style={[
                      styles.presetChip,
                      {
                        backgroundColor: selectedQuest === q ? theme.primaryLight : theme.cardHover,
                        borderColor: selectedQuest === q ? theme.primary : theme.cardBorder,
                      },
                    ]}
                  >
                    <Text
                      style={[
                        styles.presetText,
                        { color: selectedQuest === q ? theme.primary : theme.textSecondary },
                      ]}
                    >
                      {q}
                    </Text>
                  </TouchableOpacity>
                ))}
              </View>

              <View style={styles.scenarioRow}>
                <TouchableOpacity
                  onPress={() => handleSimulateQuest('verified')}
                  style={[styles.scenBtn, { backgroundColor: theme.successBg }]}
                >
                  <Text style={[styles.scenText, { color: theme.success }]}>VERIFIED</Text>
                </TouchableOpacity>
                <TouchableOpacity
                  onPress={() => handleSimulateQuest('rejected')}
                  style={[styles.scenBtn, { backgroundColor: theme.dangerBg }]}
                >
                  <Text style={[styles.scenText, { color: theme.danger }]}>REJECTED</Text>
                </TouchableOpacity>
                <TouchableOpacity
                  onPress={() => handleSimulateQuest('inconclusive')}
                  style={[styles.scenBtn, { backgroundColor: theme.warningBg }]}
                >
                  <Text style={[styles.scenText, { color: theme.warning }]}>INCONCLUSIVE</Text>
                </TouchableOpacity>
              </View>

              {simResult?.claim && (
                <View style={[styles.evidenceBox, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}>
                  <Text style={[styles.compareName, { color: theme.textPrimary }]}>
                    Outcome: {simResult.claim.status} · Points: +{simResult.claim.reward_points}
                  </Text>
                  {simResult.claim.failure_reason ? (
                    <Text style={[styles.compareMeta, { color: theme.warning }]}>
                      Reason: {simResult.claim.failure_reason}
                    </Text>
                  ) : null}
                  <Text style={[styles.jsonText, { color: theme.textMuted }]}>
                    {JSON.stringify(simResult.claim.evidence, null, 2)}
                  </Text>
                </View>
              )}
            </View>
          )}
        </ScrollView>
      </AppBackground>
    </Modal>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
  },
  title: { fontSize: 16, fontWeight: '700' },
  subtitle: { fontSize: 11, marginTop: 2 },
  closeBtn: { padding: 4 },
  summaryBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderBottomWidth: 1,
    gap: 8,
  },
  summaryMetrics: {
    flexDirection: 'row',
    gap: 14,
  },
  metricBox: { gap: 1 },
  metricLabel: { fontSize: 10, fontWeight: '600' },
  metricValue: { fontSize: 13, fontWeight: '800' },
  quickActions: { flexDirection: 'row', gap: 6 },
  randBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 7,
    borderRadius: 8,
  },
  randBtnText: { color: '#FFFFFF', fontSize: 11, fontWeight: '700' },
  clearBtn: {
    paddingHorizontal: 9,
    paddingVertical: 7,
    borderRadius: 8,
    borderWidth: 1,
  },
  clearBtnText: { fontSize: 11, fontWeight: '700' },
  tabBar: {
    flexDirection: 'row',
    borderBottomWidth: 1,
  },
  tabItem: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 5,
    paddingVertical: 10,
  },
  tabLabel: { fontSize: 12, fontWeight: '700' },
  statusBanner: {
    paddingHorizontal: 14,
    paddingVertical: 7,
  },
  statusText: { fontSize: 11, fontWeight: '600' },
  content: { padding: 14, gap: 10, paddingBottom: 36 },
  sectionLabel: { fontSize: 11, fontWeight: '800', letterSpacing: 0.4 },
  hintText: { fontSize: 11, lineHeight: 15 },
  chipScroll: { gap: 6, paddingVertical: 2 },
  chipWrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  presetChip: {
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 8,
    borderWidth: 1,
  },
  presetText: { fontSize: 11, fontWeight: '700' },
  filterChip: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 14,
    borderWidth: 1,
  },
  filterText: { fontSize: 11, fontWeight: '600' },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  cell: {
    width: '48.5%',
    borderRadius: 12,
    borderWidth: 1.2,
    padding: 10,
    gap: 6,
  },
  cellTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  iconWrap: {
    width: 28,
    height: 28,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  miniActions: { flexDirection: 'row', gap: 4 },
  miniIconBtn: {
    width: 24,
    height: 24,
    borderRadius: 6,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cellName: { fontSize: 12, fontWeight: '700' },
  cellMetaRow: { flexDirection: 'row', alignItems: 'center', gap: 4 },
  cellKw: { fontSize: 11, fontWeight: '800' },
  cellRated: { fontSize: 10 },
  stepperRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: 2,
  },
  stepBtn: {
    width: 26,
    height: 24,
    borderRadius: 6,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepBtnText: { fontSize: 13, fontWeight: '800' },
  stepCountText: { fontSize: 11, fontWeight: '800' },
  singleStateRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: 2,
  },
  statePill: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
  },
  statePillText: { fontSize: 10, fontWeight: '800' },
  blockedText: { fontSize: 10, fontWeight: '700' },
  card: {
    borderRadius: 12,
    borderWidth: 1,
    padding: 12,
    gap: 10,
  },
  inputRow: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  input: {
    flex: 1,
    borderWidth: 1,
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingVertical: 8,
    fontSize: 13,
  },
  primaryBtn: {
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 8,
  },
  primaryBtnText: { color: '#FFFFFF', fontSize: 12, fontWeight: '700' },
  quickReadingRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  quickChip: {
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 8,
    borderWidth: 1,
  },
  quickChipText: { fontSize: 11, fontWeight: '700' },
  compareRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 7,
    borderBottomWidth: StyleSheet.hairlineWidth,
  },
  compareName: { fontSize: 12, fontWeight: '700' },
  compareMeta: { fontSize: 11, marginTop: 1 },
  predBadge: {
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 6,
  },
  predText: { fontSize: 11, fontWeight: '700' },
  scenarioRow: { flexDirection: 'row', gap: 6 },
  scenBtn: {
    flex: 1,
    paddingVertical: 9,
    borderRadius: 8,
    alignItems: 'center',
  },
  scenText: { fontSize: 11, fontWeight: '800' },
  evidenceBox: {
    borderRadius: 10,
    borderWidth: 1,
    padding: 10,
    gap: 6,
  },
  jsonText: { fontSize: 10, fontFamily: 'monospace' },
});
