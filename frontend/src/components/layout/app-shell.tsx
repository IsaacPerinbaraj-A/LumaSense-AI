'use client';

/**
 * The application shell (build spec Section 6).
 *
 * Role-aware sidebar, EN/TA switcher, notification bell with unread count, user
 * menu. Responsive down to tablet: the sidebar collapses to a slide-over below
 * `lg`, which is the width the build spec asks the app to remain usable at.
 */
import {
  Bell,
  ClipboardList,
  FileClock,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  Trash2,
  Upload,
  UserCog,
  Users,
  Video,
  X,
} from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useId, useState } from 'react';

import { LocaleSwitcher } from './locale-switcher';
import { NotificationBell } from './notification-bell';
import { Button } from '@/components/ui/button';
import { useRequireSession, type Role } from '@/lib/auth/session';
import { cn } from '@/lib/utils';

interface NavItem {
  href: string;
  labelKey: string;
  icon: typeof LayoutDashboard;
  roles: readonly Role[];
}

const CLINICAL_NAV: readonly NavItem[] = [
  {
    href: '/dashboard',
    labelKey: 'ui.nav.dashboard',
    icon: LayoutDashboard,
    roles: ['slp', 'admin', 'researcher'],
  },
  {
    href: '/participants',
    labelKey: 'ui.nav.participants',
    icon: Users,
    roles: ['slp', 'admin', 'researcher'],
  },
  {
    href: '/follow-ups',
    labelKey: 'ui.nav.followUps',
    icon: ClipboardList,
    roles: ['slp', 'admin'],
  },
  { href: '/uploads', labelKey: 'ui.nav.uploads', icon: Upload, roles: ['slp', 'admin'] },
];

/**
 * What a guardian gets instead of a clinical workspace.
 *
 * Two entries, and only two: every other destination in this shell answers 403
 * to a parent, and a sidebar of links that fail is worse than a short one. Both
 * are `roles: ['parent']`, so the filter below leaves this section empty — and
 * therefore unrendered — for everyone else. `/record/settings` is a guardian's
 * own account, not the admin deployment screen at `/admin/settings`.
 */
const PARENT_NAV: readonly NavItem[] = [
  { href: '/record', labelKey: 'ui.nav.record', icon: Video, roles: ['parent'] },
  { href: '/record/settings', labelKey: 'ui.nav.account', icon: UserCog, roles: ['parent'] },
];

const ADMIN_NAV: readonly NavItem[] = [
  { href: '/admin/users', labelKey: 'ui.nav.adminUsers', icon: ShieldCheck, roles: ['admin'] },
  { href: '/admin/audit', labelKey: 'ui.nav.adminAudit', icon: FileClock, roles: ['admin'] },
  { href: '/admin/retention', labelKey: 'ui.nav.adminRetention', icon: Trash2, roles: ['admin'] },
  { href: '/admin/settings', labelKey: 'ui.nav.adminSettings', icon: Settings, roles: ['admin'] },
];

export function AppShell({ children }: { children: React.ReactNode }): React.JSX.Element {
  const t = useTranslations();
  const locale = useLocale();
  const pathname = usePathname();
  const session = useRequireSession();
  const [menuOpen, setMenuOpen] = useState(false);

  if (session.status !== 'authenticated' || session.user === null) {
    return (
      <div
        className="flex min-h-screen items-center justify-center"
        role="status"
        aria-live="polite"
      >
        <span className="text-sm text-muted-foreground">{t('ui.state.loading')}</span>
      </div>
    );
  }

  const role = session.user.role;

  // Only sections with something in them are rendered. A parent has no clinical
  // and no administrative entries, and an empty heading reading "Clinical" tells
  // a family there is something here for them that they cannot get to.
  const sections = [
    { title: t('ui.nav.sectionRecording'), items: PARENT_NAV },
    { title: t('ui.nav.sectionClinical'), items: CLINICAL_NAV },
    { title: t('ui.nav.sectionAdmin'), items: ADMIN_NAV },
  ]
    .map((section) => ({
      title: section.title,
      items: section.items.filter((item) => item.roles.includes(role)),
    }))
    .filter((section) => section.items.length > 0);

  // Which single destination the current path belongs to.
  //
  // `/record/settings` is below `/record`, so a per-item prefix test marks both
  // parent entries current and puts two `aria-current="page"` links in one
  // sidebar — a screen reader is then told the reader is in two places at once.
  // The longest matching href wins instead: the most specific destination is the
  // one they are actually on.
  const activeHref =
    sections
      .flatMap((section) => section.items)
      .map((item) => item.href)
      .filter((href) => pathname === href || pathname.startsWith(`${href}/`))
      .sort((left, right) => right.length - left.length)[0] ?? null;

  const nav = (
    <div className="flex flex-1 flex-col gap-6 p-4">
      {sections.map((section) => (
        <NavSection
          key={section.title}
          title={section.title}
          items={section.items}
          activeHref={activeHref}
        />
      ))}
    </div>
  );

  return (
    <div className="min-h-screen bg-background" lang={locale}>
      <a href="#main" className="skip-link">
        {t('ui.app.skipToContent')}
      </a>

      {/* Sidebar: fixed from lg up, slide-over below. */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r bg-card lg:flex">
        <BrandMark />
        {nav}
      </aside>

      {menuOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-foreground/40"
            aria-label={t('ui.nav.closeMenu')}
            onClick={() => {
              setMenuOpen(false);
            }}
          />
          <aside className="absolute inset-y-0 left-0 flex w-64 flex-col border-r bg-card">
            <div className="flex items-center justify-between">
              <BrandMark />
              <Button
                variant="ghost"
                size="icon"
                className="mr-2"
                aria-label={t('ui.nav.closeMenu')}
                onClick={() => {
                  setMenuOpen(false);
                }}
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </Button>
            </div>
            {nav}
          </aside>
        </div>
      )}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b bg-background/95 px-4 backdrop-blur sm:px-6">
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            aria-label={t('ui.nav.openMenu')}
            aria-expanded={menuOpen}
            onClick={() => {
              setMenuOpen(true);
            }}
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </Button>

          <div className="ml-auto flex items-center gap-2">
            <LocaleSwitcher />
            {/* The bell stays for a guardian: `/notifications` is guarded by
                CurrentActorDep in backend/lumasense_api/api/routers/followups.py,
                so it answers a parent rather than 403-ing. Checked, not assumed. */}
            <NotificationBell />
            <div className="hidden items-center gap-2 border-l pl-3 sm:flex">
              <div className="text-right leading-tight">
                <p className="text-sm font-medium">{session.user.name}</p>
                <p className="text-xs text-muted-foreground">{t(`role.${role}.label`)}</p>
              </div>
            </div>
            <Button
              variant="ghost"
              size="icon"
              aria-label={t('ui.auth.signOut')}
              onClick={() => {
                void session.signOut();
              }}
            >
              <LogOut className="h-5 w-5" aria-hidden="true" />
            </Button>
          </div>
        </header>

        <main id="main" className="px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}

function BrandMark(): React.JSX.Element {
  const t = useTranslations();
  return (
    <div className="flex h-16 items-center gap-2 border-b px-4">
      <span
        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-primary text-sm font-bold text-primary-foreground"
        aria-hidden="true"
      >
        LS
      </span>
      <div className="leading-tight">
        <p className="text-sm font-semibold">{t('ui.app.name')}</p>
        <p className="text-xs text-muted-foreground">{t('ui.app.institution')}</p>
      </div>
    </div>
  );
}

/**
 * One labelled group of destinations.
 *
 * Each group is its own `nav` landmark labelled by its own visible heading,
 * rather than one landmark labelled "Clinical" containing everything: a parent's
 * sidebar has no clinical section, and a landmark named after a section that is
 * not there is a lie to a screen reader.
 */
function NavSection({
  title,
  items,
  activeHref,
}: {
  title: string;
  items: readonly NavItem[];
  activeHref: string | null;
}): React.JSX.Element {
  const t = useTranslations();
  const headingId = useId();
  return (
    <nav aria-labelledby={headingId}>
      <p
        id={headingId}
        className="px-3 pb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground"
      >
        {title}
      </p>
      <ul className="space-y-1">
        {items.map((item) => {
          const active = item.href === activeHref;
          const Icon = item.icon;
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
                  active
                    ? 'bg-accent text-accent-foreground'
                    : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground',
                )}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {t(item.labelKey)}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

export { Bell };
