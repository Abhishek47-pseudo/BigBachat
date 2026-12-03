import React from 'react';
import { View, Text, StyleSheet, TouchableOpacity, Platform } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useTheme } from '../theme/ThemeContext';

export const TABS = [
  { id: 'overview', label: 'Overview', icon: 'grid-outline', activeIcon: 'grid' },
  { id: 'forecast', label: 'Outlook', icon: 'trending-up-outline', activeIcon: 'trending-up' },
  { id: 'assistant', label: 'Coach', icon: 'chatbubbles-outline', activeIcon: 'chatbubbles', isProminent: true },
  { id: 'anomalies', label: 'Alerts', icon: 'alert-circle-outline', activeIcon: 'alert-circle' },
  { id: 'journey', label: 'Journey', icon: 'trophy-outline', activeIcon: 'trophy' },
];

export default function TabBar({ activeTab, onTabSelect }) {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();

  // If phone has its own navigation bar enabled (3-button or gesture bar), insets.bottom is > 0.
  // Dynamically move the tab bar up so it is never obscured by the device's navigation bar.
  const dynamicBottomPadding = insets.bottom > 0 ? insets.bottom + 6 : 12;

  return (
    <View
      style={[
        styles.container,
        {
          backgroundColor: theme.tabBarBg,
          borderTopColor: theme.tabBarBorder,
          paddingBottom: dynamicBottomPadding,
        },
      ]}
    >
      <View style={styles.tabsRow}>
        {TABS.map(tab => {
          const isActive = activeTab === tab.id;

          if (tab.isProminent) {
            return (
              <TouchableOpacity
                key={tab.id}
                onPress={() => onTabSelect(tab.id)}
                style={styles.prominentTabContainer}
                activeOpacity={0.8}
                accessibilityRole="tab"
                accessibilityState={{ selected: isActive }}
                accessibilityLabel={tab.label}
              >
                <View
                  style={[
                    styles.prominentButton,
                    {
                      backgroundColor: isActive ? theme.primary : theme.primaryLight,
                      borderColor: isActive ? theme.primaryBorder : 'transparent',
                    },
                  ]}
                >
                  <Ionicons
                    name={isActive ? tab.activeIcon : tab.icon}
                    size={22}
                    color={isActive ? '#FFFFFF' : theme.primary}
                  />
                </View>
                <Text
                  style={[
                    styles.prominentLabel,
                    {
                      color: isActive ? theme.primary : theme.textSecondary,
                      fontWeight: isActive ? '700' : '600',
                    },
                  ]}
                >
                  {tab.label}
                </Text>
              </TouchableOpacity>
            );
          }

          return (
            <TouchableOpacity
              key={tab.id}
              onPress={() => onTabSelect(tab.id)}
              style={styles.regularTab}
              activeOpacity={0.7}
              accessibilityRole="tab"
              accessibilityState={{ selected: isActive }}
              accessibilityLabel={tab.label}
            >
              <View style={styles.iconWrapper}>
                <Ionicons
                  name={isActive ? tab.activeIcon : tab.icon}
                  size={21}
                  color={isActive ? theme.primary : theme.textMuted}
                />
                {tab.id === 'anomalies' && (
                  <View style={[styles.badgeDot, { backgroundColor: theme.danger }]} />
                )}
              </View>
              <Text
                style={[
                  styles.tabLabel,
                  {
                    color: isActive ? theme.textPrimary : theme.textMuted,
                    fontWeight: isActive ? '700' : '500',
                  },
                ]}
              >
                {tab.label}
              </Text>
            </TouchableOpacity>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    borderTopWidth: 1,
    paddingTop: 8,
    paddingHorizontal: 12,
  },
  tabsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-around',
  },
  regularTab: {
    alignItems: 'center',
    justifyContent: 'center',
    minWidth: 64,
    minHeight: 44, // WCAG AA minimum touch target
    paddingVertical: 4,
  },
  iconWrapper: {
    position: 'relative',
    marginBottom: 4,
  },
  badgeDot: {
    position: 'absolute',
    top: -2,
    right: -4,
    width: 7,
    height: 7,
    borderRadius: 4,
  },
  tabLabel: {
    fontSize: 11,
    letterSpacing: 0.2,
  },
  prominentTabContainer: {
    alignItems: 'center',
    justifyContent: 'center',
    minWidth: 70,
    marginTop: -14, // Slightly elevated center item
  },
  prominentButton: {
    width: 44,
    height: 44,
    borderRadius: 22,
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 4,
    shadowColor: '#0F766E',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.3,
    shadowRadius: 6,
    elevation: 4,
  },
  prominentLabel: {
    fontSize: 11,
    letterSpacing: 0.2,
  },
});
