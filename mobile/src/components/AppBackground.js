import React from 'react';
import { Platform, StyleSheet, View } from 'react-native';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';
import { useTheme } from '../theme/ThemeContext';

export default function AppBackground({ children, style }) {
  const { theme } = useTheme();
  const colors = theme.gradientColors || ['#092031', '#0B2E48', '#09466F'];
  const stops = [
    { offset: '0%', color: colors[0] },
    { offset: '55%', color: colors[1] || colors[0] },
    { offset: '100%', color: colors[2] || colors[1] || colors[0] },
  ];

  if (Platform.OS === 'web') {
    return (
      <View
        style={[
          styles.container,
          {
            backgroundColor: theme.bgSolid || colors[0],
            backgroundImage: theme.gradientCss,
          },
          style,
        ]}
      >
        {children}
      </View>
    );
  }

  return (
    <View style={[styles.container, { backgroundColor: theme.bgSolid || colors[0] }, style]}>
      <Svg
        pointerEvents="none"
        width="100%"
        height="100%"
        style={StyleSheet.absoluteFillObject}
        preserveAspectRatio="none"
      >
        <Defs>
          <LinearGradient id="appBgGradient" x1="0%" y1="0%" x2="100%" y2="100%">
            {stops.map(stop => (
              <Stop key={stop.offset} offset={stop.offset} stopColor={stop.color} stopOpacity="1" />
            ))}
          </LinearGradient>
        </Defs>
        <Rect x="0" y="0" width="100%" height="100%" fill="url(#appBgGradient)" />
      </Svg>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
});
