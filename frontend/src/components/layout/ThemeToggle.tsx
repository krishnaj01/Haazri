import { HiOutlineMoon, HiOutlineSun } from 'react-icons/hi2';

import { useAppDispatch, useAppSelector } from '@/app/hooks';
import { IconButton } from '@/components/ui';
import { selectTheme, themeToggled } from '@/features/theme/themeSlice';

export function ThemeToggle() {
  const dispatch = useAppDispatch();
  const dark = useAppSelector(selectTheme) === 'dark';
  return (
    <IconButton
      icon={dark ? HiOutlineSun : HiOutlineMoon}
      label={dark ? 'Switch to light theme' : 'Switch to dark theme'}
      onClick={() => dispatch(themeToggled())}
    />
  );
}
