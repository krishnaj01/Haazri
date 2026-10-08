import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { DEFAULT_THEME } from "@/themes";
import { useTheme } from "@/hooks/useTheme";
import { useTypographyStore, useAuthStore, useToastStore } from "@/store";
import { Typography } from "@/components/Typography";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Tooltip } from "@/components/ui/Tooltip";
import { getIconComponent } from "@/utils";

// --- ThemeTab ---
export const ThemeTabHeader = () => (
  <Typography variant="h6" className="mb-2 flex gap-2">
    {getIconComponent("Palette", 20)}
    Choose Theme
  </Typography>
);

export const ThemeTabContent = () => {
  const { currentTheme, themes, changeTheme } = useTheme();
  const { addToast } = useToastStore();
  const themeListRef = React.useRef<HTMLDivElement>(null);

  const handleThemeSelect = (themeName: string) => {
    const currentScrollTop = themeListRef.current?.scrollTop || 0;
    changeTheme(themeName);
    addToast({ message: `Theme changed to ${themeName}`, variant: "info" });
    requestAnimationFrame(() => {
      if (themeListRef.current) {
        themeListRef.current.scrollTop = currentScrollTop;
      }
    });
  };

  // Add this function for random theme selection
  const handleRandomTheme = () => {
    if (themes.length === 0) return;
    // Exclude current theme from random selection if more than 1 theme
    const availableThemes = themes.length > 1
      ? themes.filter(t => t.name !== currentTheme.name)
      : themes;
    const randomTheme = availableThemes[Math.floor(Math.random() * availableThemes.length)];
    handleThemeSelect(randomTheme.name);
  };

  const ColorSwatch = ({ theme }: { theme: any }) => (
    <div
      className="flex items-center gap-1 p-3 rounded-lg border"
      data-theme={theme.name}
    >
      <div className="w-3 h-3 rounded-full bg-primary border border-base-content/20"></div>
      <div className="w-3 h-3 rounded-full bg-secondary border border-base-content/20"></div>
      <div className="w-3 h-3 rounded-full bg-accent border border-base-content/20"></div>
      <div className="w-3 h-3 rounded-full bg-neutral border border-base-content/20"></div>
    </div>
  );

  return (
    <div className="flex-1">
      <div className="flex justify-end mb-2">
        <button
          className="btn btn-sm btn-outline gap-2"
          onClick={handleRandomTheme}
          type="button"
        >
          {getIconComponent("Shuffle", 16)}
          Random Theme
        </button>
      </div>
      <div
        className="grid grid-cols-1 gap-3 max-h-full overflow-y-auto"
        ref={themeListRef}
      >
        {themes.map((theme) => (
          <Tooltip key={theme.name} tip={theme.displayName} position="left">
            <div
              className={`p-4 rounded-lg border cursor-pointer transition-all ${
                currentTheme.name === theme.name
                  ? "border-primary bg-primary/10"
                  : "border-dashed border-base-content/30 hover:border-primary/50"
              }`}
              onClick={() => handleThemeSelect(theme.name)}
              tabIndex={0}
              role="button"
              style={{ cursor: "pointer" }}
            >
              <div className="flex items-center justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-2 justify-between">
                    <Typography variant="body2" className="font-medium">
                      {theme.displayName}
                    </Typography>
                    <div className="w-fit">
                      <ColorSwatch theme={theme} />
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </Tooltip>
        ))}
      </div>
      <div className="fixed bottom-16 bg-base-200 min-w-full left-0 p-4 pl-10 rounded-lg mt-4">
        <Typography variant="body2" className="font-medium mb-2">
          Current Theme: {currentTheme.displayName}
        </Typography>
        <Typography variant="caption" className="text-base-content/60">
          {currentTheme.isDark ? "Dark" : "Light"} theme • Colors update
          instantly across the entire application
        </Typography>
      </div>
    </div>
  );
};

export const ThemeTabFooter = () => {
  const { changeTheme } = useTheme();
  const { addToast } = useToastStore();
  const handleReset = () => {
    changeTheme(DEFAULT_THEME);
    addToast({ message: "Theme reset to default", variant: "info" });
  };
  return (
    <Button
      onClick={handleReset}
      className="btn btn-primary btn-sm w-full gap-2"
    >
      {getIconComponent("RotateCcw", 16)}
      Reset to Default
    </Button>
  );
};

// --- FontFamilyTab ---
export const FontFamilyTabHeader = () => (
  <Typography variant="h6" className="mb-4 flex gap-2">
    {getIconComponent("Pencil", 20)}
    Choose Font Family
  </Typography>
);

export const FontFamilyTabContent = () => {
  const { customization, fontFamilies, updateCustomization } = useTypographyStore();
  const { addToast } = useToastStore();
  const [tempCustomization, setTempCustomization] = useState(customization);

  const handleFontChange = (fontFamily: string) => {
    const newSettings = { ...tempCustomization, fontFamily };
    setTempCustomization(newSettings);
    updateCustomization(newSettings);
    addToast({ message: `Font changed to ${fontFamily}`, variant: "info" });
  };

  return (
    <div className="grid grid-cols-1 gap-2 max-h-full overflow-y-auto">
      {fontFamilies.map((font) => (
        <Tooltip key={font.name} tip={font.name} position="left">
          <div
            className={`p-3 rounded-lg border cursor-pointer transition-all ${
              customization.fontFamily === font.value
                ? "border-primary bg-primary/10"
                : "border-base-300 hover:border-primary/50"
            }`}
            onClick={() => handleFontChange(font.value)}
            tabIndex={0}
            role="button"
            style={{ cursor: "pointer" }}
          >
            <div className="flex justify-between items-center mb-2">
              <Typography variant="body2" className="font-medium">
                {font.name}
              </Typography>
              <Typography variant="caption" className="opacity-60">
                {font.preview}
              </Typography>
            </div>
            <div
              className="text-sm text-base-content/80"
              style={{ fontFamily: font.value }}
            >
              The quick brown fox jumps over the lazy dog
            </div>
          </div>
        </Tooltip>
      ))}
    </div>
  );
};

export const FontFamilyTabFooter = () => {
  const { fontFamilies, updateCustomization } = useTypographyStore();
  const { addToast } = useToastStore();
  const handleReset = () => {
    const defaultFont = fontFamilies[0]?.value || 'Inter, sans-serif';
    updateCustomization({ fontFamily: defaultFont });
    addToast({ message: "Font reset to default", variant: "info" });
  };
  return (
    <Button
      onClick={handleReset}
      className="btn btn-primary btn-sm w-full gap-2"
    >
      {getIconComponent("RotateCcw", 16)}
      Reset to Default
    </Button>
  );
};

// --- TypographyTab ---
export const TypographyTabHeader = () => (
  <Typography variant="h6" className="mb-4 flex gap-2">
    {getIconComponent("Type", 20)}
    Font Size & Weight
  </Typography>
);

/** Labelled range slider (module level so it keeps identity across renders). */
const SliderControl = ({
  label,
  value,
  onChange,
  min,
  max,
  step = 0.1,
  unit = "",
  description,
}: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  min: number;
  max: number;
  step?: number;
  unit?: string;
  description?: string;
}) => (
  <div>
    <div className="flex justify-between items-center">
      <Typography variant="body2" className="font-medium">
        {label}
      </Typography>
      <Typography variant="caption" className="text-primary">
        {value.toFixed(step < 1 ? 1 : 0)}
        {unit}
      </Typography>
    </div>
    <input
      type="range"
      min={min}
      max={max}
      step={step}
      value={value}
      onChange={(e) => onChange(parseFloat(e.target.value))}
      className="range range-primary range-sm cursor-pointer"
    />
    <div className="flex justify-between text-xs text-base-content/60">
      <span>
        {min}
        {unit}
      </span>
      <span>
        {max}
        {unit}
      </span>
    </div>
    {description && (
      <Typography variant="caption" className="text-base-content/60">
        {description}
      </Typography>
    )}
  </div>
);

export const TypographyTabContent = () => {
  const { customization, updateCustomization } = useTypographyStore();
  const [tempCustomization, setTempCustomization] = useState(customization);

  const typographyTabRef = React.useRef<HTMLDivElement>(null);

  const handleSliderChange = (
    key: keyof typeof customization,
    value: number
  ) => {
    const newSettings = { ...tempCustomization, [key]: value };
    setTempCustomization(newSettings);
    updateCustomization(newSettings);
  };

  const handleSliderChangeWithScroll = (
    key: keyof typeof customization,
    value: number
  ) => {
    const currentScrollTop = typographyTabRef.current?.scrollTop || 0;
    handleSliderChange(key, value);
    requestAnimationFrame(() => {
      if (typographyTabRef.current) {
        typographyTabRef.current.scrollTop = currentScrollTop;
      }
    });
  };

  return (
    <div className="flex-1 overflow-y-auto max-h-full" ref={typographyTabRef}>
      <div className="space-y-4">
        <SliderControl
          label="Font Size Scale"
          value={customization.fontScale}
          onChange={(value) =>
            handleSliderChangeWithScroll("fontScale", value)
          }
          min={0.5}
          max={2}
          step={0.1}
          unit="×"
          description="Scales all font sizes proportionally"
        />

        <SliderControl
          label="Font Weight Scale"
          value={customization.fontWeightScale}
          onChange={(value) =>
            handleSliderChangeWithScroll("fontWeightScale", value)
          }
          min={0.5}
          max={1.5}
          step={0.1}
          unit="×"
          description="Adjusts the boldness of all text"
        />

        <SliderControl
          label="Line Height Scale"
          value={customization.lineHeightScale}
          onChange={(value) =>
            handleSliderChangeWithScroll("lineHeightScale", value)
          }
          min={0.8}
          max={1.8}
          step={0.1}
          unit="×"
          description="Controls space between lines"
        />
      </div>
      <div className="divider"></div>
      <div className="space-y-4">
        <SliderControl
          label="Letter Spacing"
          value={customization.letterSpacing}
          onChange={(value) =>
            handleSliderChangeWithScroll("letterSpacing", value)
          }
          min={-0.05}
          max={0.1}
          step={0.01}
          unit="em"
          description="Space between individual letters"
        />

        <SliderControl
          label="Word Spacing"
          value={customization.wordSpacing}
          onChange={(value) =>
            handleSliderChangeWithScroll("wordSpacing", value)
          }
          min={-0.1}
          max={0.5}
          step={0.01}
          unit="em"
          description="Space between words"
        />
      </div>
    </div>
  );
};

export const TypographyTabFooter = () => {
  const { customization, updateCustomization } = useTypographyStore();
  const { addToast } = useToastStore();
  const handleReset = () => {
    const defaultSettings = {
      fontScale: 1,
      fontWeightScale: 1,
      lineHeightScale: 1,
      letterSpacing: 0,
      wordSpacing: 0,
    };
    updateCustomization({ ...customization, ...defaultSettings });
    addToast({ message: "Typography reset to default", variant: "info" });
  };
  return (
    <Button
      onClick={handleReset}
      className="btn btn-primary btn-sm w-full gap-2"
    >
      {getIconComponent("RotateCcw", 16)}
      Reset to Default
    </Button>
  );
};

// --- ProfileTab ---
export const ProfileTabHeader = () => (
  <Typography variant="h6" className="mb-4 flex gap-2">
    {getIconComponent("User", 20)}
    Profile
  </Typography>
);

export const ProfileTabContent = () => {
  const user = useAuthStore((st) => st.user);
  if (!user) return null;
  const rows: Array<[string, React.ReactNode]> = [
    ['Email', user.email],
    ['Role', user.role ? user.role.charAt(0) + user.role.slice(1).toLowerCase() : 'Not chosen'],
    ['Status', user.status.replace('_', ' ').toLowerCase()],
    ...(user.role === 'STUDENT'
      ? ([
          ['Attendance device', user.has_active_device ? 'Registered' : 'Not registered'],
          ['Devices used', String(user.devices_used)],
        ] as Array<[string, React.ReactNode]>)
      : []),
  ];
  return (
    <div className="flex h-full flex-col">
      <div className="flex flex-col items-center gap-4">
        <Avatar src={user.avatar_url ?? undefined} alt={user.name} size="lg" placeholder={user.name.slice(0, 2).toUpperCase()} />
        <div className="text-center">
          <Typography variant="body1" className="font-semibold">
            {user.name}
          </Typography>
          <Typography variant="caption" className="text-base-content/60">
            {user.email}
          </Typography>
        </div>
        <div className="mt-4 w-full space-y-3">
          {rows.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-4">
              <Typography variant="caption" className="text-base-content/60">
                {label}
              </Typography>
              <Typography variant="caption" className="truncate capitalize">
                {value}
              </Typography>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export const ProfileTabFooter = () => {
  const logout = useAuthStore((st) => st.logout);
  const { addToast } = useToastStore();
  const navigate = useNavigate();
  return (
    <Button
      variant="error"
      outline
      size="sm"
      className="w-full gap-2"
      onClick={async () => {
        await logout().catch(() => undefined);
        addToast({ message: 'Signed out', variant: 'info' });
        navigate('/login', { replace: true });
      }}
    >
      {getIconComponent('LogOut', 16)}
      Sign out
    </Button>
  );
};
