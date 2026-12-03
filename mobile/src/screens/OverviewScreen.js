import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  RefreshControl,
  TouchableOpacity,
  useWindowDimensions,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import { useAuth } from '../context/AuthContext';
import Header from '../components/Header';
import SystemBanners from '../components/SystemBanners';
import MetricCard from '../components/MetricCard';
import SparklineChart from '../components/SparklineChart';
import InteractiveEnergyChart from '../components/InteractiveEnergyChart';
import ExplainThisModal from '../components/ExplainThisModal';
import BillEstimatorCard from '../components/BillEstimatorCard';
import EcoGamificationCard from '../components/EcoGamificationCard';
import ApplianceMonitorCard from '../components/ApplianceMonitorCard';
import DeveloperModeModal from '../components/DeveloperModeModal';
import IntegrationsHealthCard from '../components/IntegrationsHealthCard';
import { OverviewSkeleton } from '../components/SkeletonLoader';
import { KPI_DATA, SPARKLINE_24H, RECENT_ALERTS, getSparkline24H } from '../data/mockData';
import {
  getGridMetrics,
  getDemandHistory,
  getAlerts,
  getTrustDashboardStatus,
  getIntegrationsHealth,
  getNotifications,
  acknowledgeNotification,
} from '../services/api';

export default function OverviewScreen({ onNavigateToTab, onOpenAnomalyDetail, onAskAssistant, onOpenProfile }) {
  const { theme, isLoadingSkeleton } = useTheme();
  const { activeHousehold, activeMeterId, isDemoMode } = useAuth();
  const { width: winWidth } = useWindowDimensions();
  const isTablet = winWidth >= 768;
  const [explainTopic, setExplainTopic] = useState(null);
  const [kpiData, setKpiData] = useState(KPI_DATA);
  const [sparklineData, setSparklineData] = useState(() => (typeof getSparkline24H === 'function' ? getSparkline24H() : SPARKLINE_24H));
  const [alertsData, setAlertsData] = useState(RECENT_ALERTS);
  const [trustStatus, setTrustStatus] = useState(null);
  const [integrationsHealth, setIntegrationsHealth] = useState(null);
  const [activeNotifications, setActiveNotifications] = useState([]);
  const [refreshing, setRefreshing] = useState(false);
  const [devModeVisible, setDevModeVisible] = useState(false);
  const [applianceRefreshKey, setApplianceRefreshKey] = useState(0);
  const [lastUpdated, setLastUpdated] = useState(() => `Updated at ${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`);

  const fetchLiveData = async () => {
    try {
      const targetMeter = activeMeterId || (isDemoMode ? 'MTR-001' : null);
      const [metricsRes, historyRes, alertsRes, trustRes, healthRes, notifRes] = await Promise.allSettled([
        getGridMetrics(),
        getDemandHistory(),
        getAlerts(50, targetMeter),
        targetMeter ? getTrustDashboardStatus(targetMeter) : Promise.resolve(null),
        getIntegrationsHealth(),
        getNotifications(true),
      ]);

      if (metricsRes.status === 'fulfilled' && metricsRes.value) {
        const m = metricsRes.value;
        setKpiData({
          currentDemand: m.currentDemand ?? KPI_DATA.currentDemand,
          expectedDemand: m.expectedDemand ?? KPI_DATA.expectedDemand,
          deviationPercent: m.deviationPercent ?? KPI_DATA.deviationPercent,
          peakDemandToday: m.peakDemandToday ?? KPI_DATA.peakDemandToday,
          peakDemandTime: m.peakDemandTime ?? KPI_DATA.peakDemandTime,
          anomaliesToday: m.anomaliesToday ?? KPI_DATA.anomaliesToday,
          status: 'live',
        });
      }

      if (historyRes.status === 'fulfilled' && Array.isArray(historyRes.value) && historyRes.value.length > 0) {
        setSparklineData(historyRes.value);
      } else if (typeof getSparkline24H === 'function') {
        setSparklineData(getSparkline24H());
      }

      if (alertsRes.status === 'fulfilled' && Array.isArray(alertsRes.value) && alertsRes.value.length > 0) {
        const parseTimestamp = (ts) => {
          if (!ts) return new Date();
          const str = String(ts);
          if (!str.endsWith('Z') && !str.includes('+') && str.includes('T')) {
            return new Date(str + 'Z');
          }
          return new Date(str);
        };

        const mappedAlerts = alertsRes.value.slice(0, 5).map((a, idx) => {
          const dt = parseTimestamp(a.timestamp);
          return {
            id: `alt-${a.id || idx}`,
            time: dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
            date: dt.toLocaleDateString([], { day: 'numeric', month: 'short' }),
            description: `⚠️ ${a.type || 'Power Spike'} (Meter ${a.meter_id || 'MTR-001'})`,
            severity: (a.kwh && a.forecast && a.kwh > a.forecast * 1.5) ? 'High' : 'Medium',
            anomalyId: `anom-${idx + 1}`,
          };
        });
        setAlertsData(mappedAlerts);
      }

      if (trustRes.status === 'fulfilled' && trustRes.value) {
        setTrustStatus(trustRes.value);
      }
      if (healthRes.status === 'fulfilled' && healthRes.value) {
        setIntegrationsHealth(healthRes.value);
      }
      if (notifRes.status === 'fulfilled' && notifRes.value?.notifications) {
        setActiveNotifications(notifRes.value.notifications);
      }

      const formattedNow = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      setLastUpdated(`Updated at ${formattedNow}`);
    } catch (err) {
      console.warn('[OverviewScreen] Failed to fetch live data from backend:', err);
    }
  };

  useEffect(() => {
    fetchLiveData();
    const interval = setInterval(fetchLiveData, 5000);
    return () => clearInterval(interval);
  }, []);

  const onRefresh = async () => {
    setRefreshing(true);
    await fetchLiveData();
    setRefreshing(false);
  };

  return (
    <View style={[styles.container, { backgroundColor: theme.bg }]}>
      <Header
        title="BigBachat"
        lastUpdated={activeHousehold ? `${activeHousehold.name} • ${lastUpdated}` : lastUpdated}
        showStatus={true}
        onOpenProfile={onOpenProfile}
      />
      <SystemBanners onRefresh={onRefresh} />

      {isLoadingSkeleton ? (
        <OverviewSkeleton />
      ) : (
        <ScrollView
          style={styles.scrollArea}
          contentContainerStyle={styles.scrollContent}
          showsVerticalScrollIndicator={false}
          refreshControl={
            <RefreshControl
              refreshing={refreshing}
              onRefresh={onRefresh}
              tintColor={theme.primary}
              colors={[theme.primary]}
            />
          }
        >
          {/* Section: Operational KPI Grid (2 x 2) */}
          <View style={styles.sectionHeaderRow}>
            <Text style={[styles.sectionTitle, { color: theme.textSecondary }]}>
              {isTablet ? 'TABLET DASHBOARD EXPLORER • LIVE POWER & SAVINGS' : 'LIVE COMMUNITY POWER & SAVINGS'}
            </Text>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <TouchableOpacity
                onPress={() => setExplainTopic('consumption')}
                style={{ flexDirection: 'row', alignItems: 'center', gap: 4, paddingHorizontal: 8, paddingVertical: 3, borderRadius: 8, backgroundColor: theme.accentSoft }}
              >
                <Ionicons name="help-circle-outline" size={14} color={theme.accent} />
                <Text style={{ color: theme.accent, fontSize: 11, fontWeight: '700' }}>Explain This</Text>
              </TouchableOpacity>
              <View style={styles.liveBadge}>
                <View style={[styles.pulseDot, { backgroundColor: theme.success }]} />
                <Text style={[styles.liveBadgeText, { color: theme.success }]}>Live Eco-Tracker</Text>
              </View>
            </View>
          </View>

          <View style={styles.kpiGrid}>
            <View style={styles.kpiRow}>
              {/* 1. Current Demand */}
              <MetricCard
                title="Power Used Now"
                value={kpiData.currentDemand}
                unit="kWh"
                deviation={`▲ ${kpiData.deviationPercent >= 0 ? '+' : ''}${kpiData.deviationPercent}% vs normal`}
                deviationType={kpiData.deviationPercent > 5 ? 'warning' : 'neutral'}
                subText="Current electricity flow"
                style={{ flex: 1 }}
              />

              {/* 2. Expected Demand */}
              <MetricCard
                title="Normal Eco-Target"
                value={kpiData.expectedDemand}
                unit="kWh"
                subText="Ideal green baseline"
                subIcon="leaf-outline"
                style={{ flex: 1 }}
              />
            </View>

            <View style={styles.kpiRow}>
              {/* 3. Peak Demand Today */}
              <MetricCard
                title="Peak Rush Today"
                value={kpiData.peakDemandToday}
                unit="kWh"
                subText={`Highest draw at ${kpiData.peakDemandTime}`}
                subIcon="time-outline"
                subColor={theme.accent}
                style={{ flex: 1 }}
              />

              {/* 4. Anomalies Today */}
              <MetricCard
                title="Unusual Spikes"
                value={kpiData.anomaliesToday}
                unit=""
                subText={`${kpiData.anomaliesToday} Costly surges detected`}
                subIcon="alert-circle"
                subColor={theme.danger}
                style={{ flex: 1 }}
              />
            </View>
          </View>

          {/* Section: Module 1 - Bachat Engine Bill Predictor & Slab Tracker */}
          <BillEstimatorCard
            meterId="MTR-001"
            onAskAssistant={onAskAssistant}
          />

          {/* Section: Live Appliance Intelligence (Normal Mode) */}
          <ApplianceMonitorCard
            householdId={activeHousehold?.id || 'HH-001'}
            meterId={activeMeterId || 'MTR-001'}
            refreshKey={applianceRefreshKey}
            onOpenDeveloperMode={() => setDevModeVisible(true)}
          />

          {/* Section: Module 6 - Eco-Gamification & Carbon Offset Tracker */}
          <EcoGamificationCard
            key={`gami-${applianceRefreshKey}`}
            meterId={activeMeterId || 'MTR-001'}
            householdId={activeHousehold?.id || 'HH-001'}
            onAskAssistant={onAskAssistant}
          />

          {/* Section: 24-Hour Sparkline Card */}
          <View
            style={[
              styles.card,
              {
                backgroundColor: theme.cardBg,
                borderColor: theme.cardBorder,
              },
            ]}
          >
            <View style={styles.cardHeader}>
              <View>
                <Text style={[styles.cardTitle, { color: theme.textPrimary }]}>
                  24-Hour Power Usage vs. Green Target
                </Text>
                <Text style={[styles.cardSubtitle, { color: theme.textMuted }]}>
                  Tap along the curve to see peak hours &amp; bill-saving windows
                </Text>
              </View>
              <TouchableOpacity
                onPress={() => onNavigateToTab('forecast')}
                style={styles.cardActionBtn}
              >
                <Text style={[styles.cardActionText, { color: theme.accent }]}>Outlook</Text>
                <Ionicons name="chevron-forward" size={14} color={theme.accent} />
              </TouchableOpacity>
            </View>

            <SparklineChart data={sparklineData} height={140} />
          </View>

          {/* Section: Interactive Consumption Explorer (Line / Bar / Pie + Explain This) */}
          <InteractiveEnergyChart
            title="Interactive Consumption & Appliance Breakdown"
            points={sparklineData}
            onExplain={() => setExplainTopic('appliances')}
          />

          <ExplainThisModal
            visible={!!explainTopic}
            topic={explainTopic || 'consumption'}
            onClose={() => setExplainTopic(null)}
          />

          {/* Section: Phase 23 Trust & Freshness Status */}
          {trustStatus && (
            <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
              <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <Text style={[styles.cardTitle, { color: theme.textPrimary }]}>
                  Data Trust &amp; Freshness
                </Text>
                <Text style={{ fontSize: 11, fontWeight: '700', color: theme.primary }}>
                  {(trustStatus.overallFreshness || 'OBSERVED').toUpperCase()}
                </Text>
              </View>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 6 }}>
                {(trustStatus.sources || []).slice(0, 4).map((src, idx) => (
                  <View
                    key={idx}
                    style={{
                      paddingHorizontal: 8,
                      paddingVertical: 4,
                      borderRadius: 8,
                      backgroundColor: theme.cardHover,
                      borderWidth: 1,
                      borderColor: theme.cardBorder,
                    }}
                  >
                    <Text style={{ fontSize: 11, fontWeight: '600', color: theme.textPrimary }}>
                      {src.source}: {src.status}
                    </Text>
                  </View>
                ))}
              </View>
              <Text style={{ fontSize: 11, color: theme.textMuted }}>
                Observed meter readings, predicted forecasts, and simulated savings are tracked separately.
              </Text>
            </View>
          )}

          {/* Section: Phase 24 External Integrations & Active Alerts */}
          <IntegrationsHealthCard
            health={integrationsHealth}
            notifications={activeNotifications}
            onAcknowledge={async id => {
              try {
                await acknowledgeNotification(id);
                setActiveNotifications(prev => prev.filter(n => n.notification_id !== id));
              } catch (e) {}
            }}
            onRefresh={fetchLiveData}
          />

          {/* Section: Recent Alerts */}
          <View style={styles.sectionHeaderRow}>
            <Text style={[styles.sectionTitle, { color: theme.textSecondary }]}>
              ENERGY &amp; BILL SAVINGS ALERTS
            </Text>
            <TouchableOpacity onPress={() => onNavigateToTab('anomalies')}>
              <Text style={[styles.viewAllText, { color: theme.accent }]}>{`View all (${alertsData.length})`}</Text>
            </TouchableOpacity>
          </View>

          <View style={styles.alertsContainer}>
            {alertsData.map(alert => {
              const isHigh = alert.severity === 'High';
              return (
                <TouchableOpacity
                  key={alert.id}
                  style={[
                    styles.alertCard,
                    {
                      backgroundColor: theme.cardBg,
                      borderColor: theme.cardBorder,
                    },
                  ]}
                  onPress={() => onOpenAnomalyDetail(alert.anomalyId)}
                  activeOpacity={0.7}
                >
                  <View style={styles.alertLeft}>
                    <View
                      style={[
                        styles.severityDot,
                        { backgroundColor: isHigh ? theme.danger : theme.warning },
                      ]}
                    />
                    <View style={styles.alertContent}>
                      <View style={styles.alertTimeRow}>
                        <Text style={[styles.alertTime, { color: theme.textSecondary }]}>
                          {alert.time}
                        </Text>
                        <View
                          style={[
                            styles.severityChip,
                            {
                              backgroundColor: isHigh ? theme.dangerBg : theme.warningBg,
                              borderColor: isHigh ? theme.dangerBorder : theme.warningBorder,
                            },
                          ]}
                        >
                          <Text
                            style={[
                              styles.severityChipText,
                              { color: isHigh ? theme.danger : theme.warning },
                            ]}
                          >
                            {alert.severity}
                          </Text>
                        </View>
                      </View>
                      <Text style={[styles.alertDesc, { color: theme.textPrimary }]}>
                        {alert.description}
                      </Text>
                    </View>
                  </View>
                  <Ionicons name="chevron-forward" size={16} color={theme.textMuted} />
                </TouchableOpacity>
              );
            })}
          </View>

          {/* Prominent Callout Card at Bottom: Ask Why Demand Changed */}
          <TouchableOpacity
            style={[
              styles.askAssistantCard,
              {
                backgroundColor: theme.cardBgElevated,
                borderColor: theme.primaryBorder,
              },
            ]}
            onPress={() => onAskAssistant('Why was electricity demand so high today, and how can I save on my bill?')}
            activeOpacity={0.8}
          >
            <View style={styles.askContent}>
              <View style={[styles.askIconCircle, { backgroundColor: theme.primaryLight }]}>
                <Ionicons name="sparkles" size={20} color={theme.primary} />
              </View>
              <View style={styles.askTexts}>
                <Text style={[styles.askTitle, { color: theme.textPrimary }]}>
                  Ask BigBachat AI: How to Save Money &amp; Power
                </Text>
                <Text style={[styles.askSubtitle, { color: theme.textSecondary }]}>
                  "How can I lower my electricity bill today?" · Pocket &amp; planet tips
                </Text>
              </View>
            </View>
            <View style={[styles.askButton, { backgroundColor: theme.primary }]}>
              <Ionicons name="arrow-forward" size={18} color="#FFFFFF" />
            </View>
          </TouchableOpacity>
        </ScrollView>
      )}

      <DeveloperModeModal
        visible={devModeVisible}
        onClose={() => setDevModeVisible(false)}
        householdId={activeHousehold?.id || 'HH-001'}
        meterId={activeMeterId || 'MTR-001'}
        onDataChanged={() => setApplianceRefreshKey(k => k + 1)}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  scrollArea: {
    flex: 1,
  },
  scrollContent: {
    padding: 16,
    paddingBottom: 36,
    gap: 14,
  },
  sectionHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 2,
    marginTop: 4,
  },
  sectionTitle: {
    fontSize: 11,
    fontWeight: '700',
    letterSpacing: 0.6,
  },
  liveBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
  },
  pulseDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
  },
  liveBadgeText: {
    fontSize: 11,
    fontWeight: '700',
  },
  kpiGrid: {
    gap: 10,
  },
  kpiRow: {
    flexDirection: 'row',
    gap: 10,
  },
  card: {
    borderRadius: 14,
    borderWidth: 1,
    padding: 16,
  },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    marginBottom: 8,
  },
  cardTitle: {
    fontSize: 14,
    fontWeight: '700',
  },
  cardSubtitle: {
    fontSize: 11,
    marginTop: 2,
  },
  cardActionBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 2,
  },
  cardActionText: {
    fontSize: 12,
    fontWeight: '700',
  },
  viewAllText: {
    fontSize: 12,
    fontWeight: '600',
  },
  alertsContainer: {
    gap: 8,
  },
  alertCard: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
  },
  alertLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    flex: 1,
  },
  severityDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  alertContent: {
    flex: 1,
    gap: 3,
  },
  alertTimeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  alertTime: {
    fontSize: 11,
    fontFamily: 'monospace',
  },
  severityChip: {
    paddingHorizontal: 6,
    paddingVertical: 1,
    borderRadius: 4,
    borderWidth: 1,
  },
  severityChipText: {
    fontSize: 10,
    fontWeight: '700',
  },
  alertDesc: {
    fontSize: 12,
    fontWeight: '500',
    lineHeight: 16,
  },
  askAssistantCard: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: 16,
    borderRadius: 14,
    borderWidth: 1.5,
    marginTop: 6,
  },
  askContent: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    flex: 1,
  },
  askIconCircle: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
  },
  askTexts: {
    flex: 1,
  },
  askTitle: {
    fontSize: 14,
    fontWeight: '700',
  },
  askSubtitle: {
    fontSize: 11,
    marginTop: 2,
    lineHeight: 15,
  },
  askButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
