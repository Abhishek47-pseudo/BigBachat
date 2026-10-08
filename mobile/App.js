import React, { useState } from 'react';
import { StyleSheet, SafeAreaView, View, Platform, StatusBar as RNStatusBar } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { ThemeProvider, useTheme } from './src/theme/ThemeContext';
import TabBar from './src/components/TabBar';
import OverviewScreen from './src/screens/OverviewScreen';
import ForecastScreen from './src/screens/ForecastScreen';
import AnomaliesScreen from './src/screens/AnomaliesScreen';
import AssistantScreen from './src/screens/AssistantScreen';
import AnomalyDetailModal from './src/components/AnomalyDetailModal';
import { ANOMALIES_LIST } from './src/data/mockData';

function MainApp() {
  const { theme, isDark } = useTheme();
  const [activeTab, setActiveTab] = useState('overview');
  const [assistantQuery, setAssistantQuery] = useState('');
  const [rootModalAnomaly, setRootModalAnomaly] = useState(null);

  const handleNavigateToTab = tabId => {
    setActiveTab(tabId);
  };

  const handleAskAssistant = query => {
    setAssistantQuery(query);
    setActiveTab('assistant');
  };

  const handleOpenAnomalyDetail = anomalyId => {
    const found = ANOMALIES_LIST.find(a => a.id === anomalyId);
    if (found) {
      setRootModalAnomaly(found);
    } else {
      setActiveTab('anomalies');
    }
  };

  return (
    <SafeAreaView style={[styles.safeArea, { backgroundColor: theme.bg }]}>
      <StatusBar style={isDark ? 'light' : 'dark'} />
      <View style={[styles.appContainer, { backgroundColor: theme.bg }]}>
        {/* Screen Routing */}
        <View style={styles.screenContainer}>
          {activeTab === 'overview' && (
            <OverviewScreen
              onNavigateToTab={handleNavigateToTab}
              onOpenAnomalyDetail={handleOpenAnomalyDetail}
              onAskAssistant={handleAskAssistant}
            />
          )}

          {activeTab === 'forecast' && <ForecastScreen />}

          {activeTab === 'anomalies' && (
            <AnomaliesScreen
              onExplainAnomaly={query => handleAskAssistant(query)}
            />
          )}

          {activeTab === 'assistant' && (
            <AssistantScreen
              initialQuery={assistantQuery}
              onClearInitialQuery={() => setAssistantQuery('')}
            />
          )}
        </View>

        {/* Global Bottom Tab Bar */}
        <TabBar activeTab={activeTab} onTabSelect={setActiveTab} />

        {/* Root Anomaly Detail Modal (e.g. when triggered from Overview alert) */}
        <AnomalyDetailModal
          visible={!!rootModalAnomaly}
          anomaly={rootModalAnomaly}
          onClose={() => setRootModalAnomaly(null)}
          onExplainAnomaly={query => {
            setRootModalAnomaly(null);
            handleAskAssistant(query);
          }}
          onToggleReviewed={() => {
            if (rootModalAnomaly) {
              rootModalAnomaly.reviewed = !rootModalAnomaly.reviewed;
            }
          }}
        />
      </View>
    </SafeAreaView>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <MainApp />
    </ThemeProvider>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    paddingTop: Platform.OS === 'android' ? RNStatusBar.currentHeight : 0,
  },
  appContainer: {
    flex: 1,
    width: '100%',
    alignSelf: 'center',
    // In web preview / tablet, frame nicely around mobile aspect ratio
    maxWidth: 500,
  },
  screenContainer: {
    flex: 1,
  },
});
