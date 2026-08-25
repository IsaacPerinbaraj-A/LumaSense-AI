'use client';

/**
 * The Report tab.
 *
 * A requested report is queued, not produced: the row exists before the PDF
 * does. `pdf_available` gates the download link, so a clinician is never
 * offered a file that would 404 — which, in front of a family, is worse than
 * being told to wait.
 *
 * The language choice is a real clinical decision, not a preference. A report a
 * family cannot read is not a report.
 */
import { Download } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';

import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Select } from '@/components/ui/select';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { useReports, useRequestReport } from '@/lib/api/queries';
import { useSession } from '@/lib/auth/session';

const LOCALES = ['en', 'ta'] as const;

export function ReportTab({ code }: { code: string }): React.JSX.Element {
  const t = useTranslations();
  const session = useSession();
  const [locale, setLocale] = useState<string>('en');

  const { data, isPending, isError } = useReports(code);
  const request = useRequestReport();
  const canRequest = session.user?.role === 'slp' || session.user?.role === 'admin';

  return (
    <div className="space-y-5">
      {canRequest && (
        <div className="flex flex-wrap items-end gap-3 rounded-lg border p-4">
          <div className="w-full space-y-1.5 sm:w-48">
            <Label htmlFor="report-locale">{t('ui.reports.language')}</Label>
            <Select
              id="report-locale"
              value={locale}
              onChange={(event) => {
                setLocale(event.target.value);
              }}
            >
              {LOCALES.map((value) => (
                <option key={value} value={value}>
                  {value === 'en' ? 'English' : 'தமிழ்'}
                </option>
              ))}
            </Select>
          </div>
          <Button
            disabled={request.isPending}
            onClick={() => {
              request.mutate({ participant_code: code, locale });
            }}
          >
            {request.isPending ? t('ui.reports.generating') : t('ui.reports.generate')}
          </Button>
        </div>
      )}

      {request.isSuccess && <Alert tone="info">{t('ui.reports.queued')}</Alert>}

      {isError ? (
        <Alert tone="danger" title={t('ui.state.errorTitle')}>
          {t('ui.state.errorBody')}
        </Alert>
      ) : isPending ? (
        <Skeleton className="h-40" />
      ) : data.items.length === 0 ? (
        <Alert tone="info">{t('ui.reports.empty')}</Alert>
      ) : (
        <Table caption={t('ui.reports.title')}>
          <TableHeader>
            <TableRow>
              <TableHead>{t('ui.reports.colCreated')}</TableHead>
              <TableHead>{t('ui.reports.colLanguage')}</TableHead>
              <TableHead>{t('ui.reports.colStatus')}</TableHead>
              <TableHead className="sr-only">{t('ui.reports.download')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((report) => (
              <TableRow key={report.id}>
                <TableCell className="tabular-nums">
                  {new Date(report.created_at).toLocaleDateString()}
                </TableCell>
                <TableCell>{report.locale === 'ta' ? 'தமிழ்' : 'English'}</TableCell>
                <TableCell>
                  {report.pdf_available ? (
                    <Badge tone="success">{t('ui.reports.ready')}</Badge>
                  ) : (
                    <Badge tone="neutral">{t('ui.reports.preparing')}</Badge>
                  )}
                </TableCell>
                <TableCell className="text-right">
                  {/* Only when the file exists. Offering a download that 404s in
                      front of a family is worse than asking them to wait. */}
                  {report.pdf_available && (
                    <Button variant="outline" size="sm">
                      <Download className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                      {t('ui.reports.download')}
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
