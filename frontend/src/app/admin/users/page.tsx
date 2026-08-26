'use client';

/** Accounts. Provisioned by an administrator; there is no self sign-up. */
import { useTranslations } from 'next-intl';

import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { useAdminUsers } from '@/lib/api/queries';

export default function AdminUsersPage(): React.JSX.Element {
  const t = useTranslations();
  const { data, isPending, isError } = useAdminUsers();

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{t('ui.admin.usersTitle')}</h1>
        <p className="text-sm text-muted-foreground">{t('ui.admin.usersSubtitle')}</p>
      </header>

      {isError ? (
        <Alert tone="danger" title={t('ui.state.forbiddenTitle')}>
          {t('ui.state.forbiddenBody')}
        </Alert>
      ) : isPending ? (
        <Skeleton className="h-64" />
      ) : (
        <Table caption={t('ui.admin.usersTitle')}>
          <TableHeader>
            <TableRow>
              <TableHead>{t('ui.admin.colName')}</TableHead>
              <TableHead>{t('ui.admin.colEmail')}</TableHead>
              <TableHead>{t('ui.admin.colRole')}</TableHead>
              <TableHead>{t('ui.admin.colActive')}</TableHead>
              <TableHead>{t('ui.admin.colLastLogin')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((user) => (
              <TableRow key={user.id}>
                <TableCell className="font-medium">{user.name}</TableCell>
                <TableCell className="text-sm text-muted-foreground">{user.email}</TableCell>
                <TableCell>{t(`role.${user.role}.label`)}</TableCell>
                <TableCell>
                  {/* Deactivation is a flag, not a delete: the audit log
                      references this row and must stay readable. */}
                  <Badge tone={user.active ? 'success' : 'neutral'}>
                    {user.active ? t('ui.admin.done') : t('ui.admin.pending')}
                  </Badge>
                </TableCell>
                <TableCell className="text-sm text-muted-foreground">
                  {user.last_login_at === null
                    ? t('ui.admin.never')
                    : new Date(user.last_login_at).toLocaleDateString()}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
