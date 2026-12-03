export const DARK_GRADIENT_COLORS = ['#092031', '#0B2E48', '#09466F'];
export const DARK_GRADIENT_CSS =
  'linear-gradient(135deg, #092031 0%, #0B2E48 55%, #09466F 100%)';

export const LIGHT_GRADIENT_COLORS = ['#FAF8F5', '#F2F7FA', '#E6F4FA'];
export const LIGHT_GRADIENT_CSS =
  'linear-gradient(135deg, #FAF8F5 0%, #F2F7FA 55%, #E6F4FA 100%)';

export const lightTheme = {
  mode: 'light',
  bg: 'transparent',
  background: 'transparent',
  bgSolid: '#FAF8F5',
  gradientColors: LIGHT_GRADIENT_COLORS,
  gradientCss: LIGHT_GRADIENT_CSS,
  cardBg: '#FFFFFF',
  cardBgElevated: '#FFFFFF',
  cardBorder: '#DCE6EE',
  cardHover: '#F1F6FA',

  // Text (warm slate-navy for high contrast)
  textPrimary: '#092031',
  textSecondary: '#2C4A63',
  textMuted: '#5C768D',
  textInverse: '#FAF8F5',

  // Primary brand & accents
  primary: '#09466F',
  primaryLight: '#E1F2FB',
  primaryBorder: '#1EA3F5',
  accent: '#1EA3F5',
  accentSoft: 'rgba(30, 163, 245, 0.12)',

  // Semantic (warm-tuned)
  danger: '#DC2626',
  dangerBg: '#FEE2E2',
  dangerBorder: '#FCA5A5',

  warning: '#D97706',
  warningBg: '#FEF3C7',
  warningBorder: '#FCD34D',

  success: '#16A34A',
  successBg: '#DCFCE7',
  successBorder: '#86EFAC',

  info: '#1EA3F5',
  infoBg: '#E6F4FA',

  // UI Chrome
  tabBarBg: 'rgba(255, 253, 250, 0.96)',
  tabBarBorder: '#DCE6EE',
  inputBg: '#F6F8FA',
  inputBorder: '#CBD8E3',
  headerBg: 'rgba(255, 253, 250, 0.94)',
  headerBorder: '#DCE6EE',
  skeletonBg: '#E2EBF2',
  skeletonHighlight: '#F4F8FB',
  modalOverlay: 'rgba(9, 32, 49, 0.50)',
  chartGrid: 'rgba(9, 70, 111, 0.12)',
  chartHistorical: '#092031',
  chartForecast: '#1EA3F5',
  chartBand: 'rgba(30, 163, 245, 0.15)',
};

export const darkTheme = {
  mode: 'dark',
  bg: 'transparent',
  background: 'transparent',
  bgSolid: '#092031',
  gradientColors: DARK_GRADIENT_COLORS,
  gradientCss: DARK_GRADIENT_CSS,
  cardBg: 'rgba(11, 35, 54, 0.94)',
  cardBgElevated: 'rgba(14, 48, 74, 0.96)',
  cardBorder: 'rgba(129, 236, 250, 0.16)',
  cardHover: 'rgba(30, 163, 245, 0.16)',

  // Text (warm ivory/off-white for comfortable reading)
  textPrimary: '#F7F5F0',
  textSecondary: '#B8D8E8',
  textMuted: '#7FA3BC',
  textInverse: '#092031',

  // Primary brand & accents
  primary: '#1EA3F5',
  primaryLight: 'rgba(30, 163, 245, 0.18)',
  primaryBorder: '#64C8FA',
  accent: '#F5B041', // Warm amber-gold accent to balance the cool navy
  accentSoft: 'rgba(245, 176, 65, 0.15)',

  // Semantic
  danger: '#EF4444',
  dangerBg: 'rgba(239, 68, 68, 0.18)',
  dangerBorder: 'rgba(239, 68, 68, 0.36)',

  warning: '#F59E0B',
  warningBg: 'rgba(245, 158, 11, 0.18)',
  warningBorder: 'rgba(245, 158, 11, 0.36)',

  success: '#10B981',
  successBg: 'rgba(16, 185, 129, 0.18)',
  successBorder: 'rgba(16, 185, 129, 0.36)',

  info: '#1EA3F5',
  infoBg: 'rgba(30, 163, 245, 0.18)',

  // UI Chrome
  tabBarBg: 'rgba(9, 32, 49, 0.96)',
  tabBarBorder: 'rgba(129, 236, 250, 0.15)',
  inputBg: 'rgba(9, 28, 43, 0.90)',
  inputBorder: 'rgba(129, 236, 250, 0.22)',
  headerBg: 'rgba(9, 32, 49, 0.95)',
  headerBorder: 'rgba(129, 236, 250, 0.14)',
  skeletonBg: 'rgba(14, 48, 74, 0.65)',
  skeletonHighlight: 'rgba(30, 163, 245, 0.22)',
  modalOverlay: 'rgba(6, 19, 30, 0.78)',
  chartGrid: 'rgba(184, 216, 232, 0.12)',
  chartHistorical: '#F7F5F0',
  chartForecast: '#1EA3F5',
  chartBand: 'rgba(30, 163, 245, 0.18)',
};
