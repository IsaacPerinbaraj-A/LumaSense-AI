/**
 * Clinical routes share the dashboard shell.
 *
 * The shell already redirects an unauthenticated visitor, so every page beneath
 * this layout is behind the session boundary without repeating the check.
 */
import { AppShell } from '@/components/layout/app-shell';

export default function ParticipantsLayout({
  children,
}: {
  children: React.ReactNode;
}): React.JSX.Element {
  return <AppShell>{children}</AppShell>;
}
