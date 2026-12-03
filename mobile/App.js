import React, { useState, useEffect } from 'react';
import { StyleSheet, View, Platform, StatusBar as RNStatusBar, Keyboard, ActivityIndicator, Modal, useWindowDimensions } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider, useSafeAreaInsets } from 'react-native-safe-area-context';
import { ThemeProvider, useTheme } from './src/theme/ThemeContext';
import { AuthProvider, useAuth } from './src/context/AuthContext';
import AppBackground from './src/components/AppBackground';
import TabBar from './src/components/TabBar';
import OverviewScreen from './src/screens/OverviewScreen';
import ForecastScreen from './src/screens/ForecastScreen';
import AnomaliesScreen from './src/screens/AnomaliesScreen';
import AssistantScreen from './src/screens/AssistantScreen';
import JourneyScreen from './src/screens/JourneyScreen';
import AuthScreen from './src/screens/AuthScreen';
import OnboardingScreen from './src/screens/OnboardingScreen';
import ProfileScreen from './src/screens/ProfileScreen';
import AnomalyDetailModal from './src/components/AnomalyDetailModal';
import { ANOMALIES_LIST } from './src/data/mockData';
import { getAnomalies } from './src/services/api';

function MainApp() {
  const { theme, isDark } = useTheme();
  const { isAuthenticated, isDemoMode, loading: authLoading, households, activeHousehold, activeMeterId } = useAuth();
  const { width: winWidth } = useWindowDimensions();
  const isTablet = winWidth >= 768;
  const insets = useSafeAreaInsets();
  const [activeTab, setActiveTab] = useState('overview');
  const [assistantQuery, setAssistantQuery] = useState('');
  const [rootModalAnomaly, setRootModalAnomaly] = useState(null);
  const [profileOpen, setProfileOpen] = useState(false);
  const [onboardingDismissed, setOnboardingDismissed] = useState(false);
  const [isKeyboardVisible, setIsKeyboardVisible] = useState(false);
  const [liveAnomalies, setLiveAnomalies] = useState(ANOMALIES_LIST);

  useEffect(() => {
    if (!isAuthenticated && !isDemoMode) return;
    getAnomalies(50, activeMeterId).then(data => {
      if (Array.isArray(data) && data.length > 0) {
        setLiveAnomalies(data);
      }
    }).catch(() => {});
  }, [isAuthenticated, isDemoMode, activeMeterId]);

  useEffect(() => {
    const showEvent = Platform.OS === 'ios' ? 'keyboardWillShow' : 'keyboardDidShow';
    const hideEvent = Platform.OS === 'ios' ? 'keyboardWillHide' : 'keyboardDidHide';

    const showSub = Keyboard.addListener(showEvent, () => setIsKeyboardVisible(true));
    const hideSub = Keyboard.addListener(hideEvent, () => setIsKeyboardVisible(false));

    return () => {
      showSub.remove();
      hideSub.remove();
    };
  }, []);

  const handleNavigateToTab = tabId => {
    setActiveTab(tabId);
  };

  const handleAskAssistant = query => {
    setAssistantQuery(query);
    setActiveTab('assistant');
  };

  const handleOpenAnomalyDetail = anomalyId => {
    const found = liveAnomalies.find(a => a.id === anomalyId) || ANOMALIES_LIST.find(a => a.id === anomalyId);
    if (found) {
      setRootModalAnomaly(found);
    } else {
      setActiveTab('anomalies');
    }
  };

  const topInset = Math.max(
    insets.top,
    Platform.OS === 'android' ? (RNStatusBar.currentHeight || 0) : 0
  );

  if (authLoading) {
    return (
      <AppBackground style={[styles.safeArea, { justifyContent: 'center', alignItems: 'center' }]}>
        <ActivityIndicator size="large" color={theme.primary} />
      </AppBackground>
    );
  }

  if (!isAuthenticated && !isDemoMode) {
    return (
      <AppBackground style={[styles.safeArea, { paddingTop: topInset }]}>
        <StatusBar style={isDark ? 'light' : 'dark'} />
        <AuthScreen />
      </AppBackground>
    );
  }

  const needsOnboarding =
    isAuthenticated &&
    !onboardingDismissed &&
    (households.length === 0 || (activeHousehold && !activeHousehold.onboarding_completed));

  if (needsOnboarding) {
    return (
      <AppBackground style={[styles.safeArea, { paddingTop: topInset }]}>
        <StatusBar style={isDark ? 'light' : 'dark'} />
        <OnboardingScreen onComplete={() => setOnboardingDismissed(true)} />
      </AppBackground>
    );
  }

  return (
    <AppBackground style={[styles.safeArea, { paddingTop: topInset }]}>
      <StatusBar style={isDark ? 'light' : 'dark'} />
      <View style={[styles.appContainer, { backgroundColor: theme.bg, maxWidth: isTablet ? 1160 : 500 }]}>
        {/* Screen Routing */}
        <View style={styles.screenContainer}>
          {activeTab === 'overview' && (
            <OverviewScreen
              onNavigateToTab={handleNavigateToTab}
              onOpenAnomalyDetail={handleOpenAnomalyDetail}
              onAskAssistant={handleAskAssistant}
              onOpenProfile={() => setProfileOpen(true)}
            />
          )}

          {activeTab === 'forecast' && <ForecastScreen onOpenProfile={() => setProfileOpen(true)} />}

          {activeTab === 'anomalies' && (
            <AnomaliesScreen
              onExplainAnomaly={query => handleAskAssistant(query)}
              onOpenProfile={() => setProfileOpen(true)}
            />
          )}

          {activeTab === 'assistant' && (
            <AssistantScreen
              initialQuery={assistantQuery}
              onClearInitialQuery={() => setAssistantQuery('')}
              onOpenProfile={() => setProfileOpen(true)}
            />
          )}

          {activeTab === 'journey' && <JourneyScreen onOpenProfile={() => setProfileOpen(true)} />}
        </View>

        {/* Global Bottom Tab Bar - hidden when typing on chat screen so typebox sits cleanly on top of keyboard */}
        {!(isKeyboardVisible && activeTab === 'assistant') && (
          <TabBar activeTab={activeTab} onTabSelect={setActiveTab} />
        )}

        {/* Profile & Household Settings Modal */}
        <Modal visible={profileOpen} animationType="slide" onRequestClose={() => setProfileOpen(false)}>
          <AppBackground style={[styles.safeArea, { paddingTop: topInset }]}>
            <ProfileScreen onClose={() => setProfileOpen(false)} />
          </AppBackground>
        </Modal>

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
    </AppBackground>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <ThemeProvider>
        <AuthProvider>
          <MainApp />
        </AuthProvider>
      </ThemeProvider>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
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
