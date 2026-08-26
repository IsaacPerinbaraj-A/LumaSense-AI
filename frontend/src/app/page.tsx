import { redirect } from 'next/navigation';

/** The root sends everyone to the dashboard; the shell redirects if signed out. */
export default function IndexPage(): never {
  redirect('/dashboard');
}
