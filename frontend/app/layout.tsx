import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { Shell } from '@/components/shell';
import { RevealProvider } from '@/components/reveal';
import './globals.css';

export const metadata: Metadata = {
  title: { default: 'BikeFlow', template: '%s | BikeFlow' },
  description: 'Historical replay of one-hour-ahead Capital Bikeshare demand forecasts.',
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <RevealProvider><Shell>{children}</Shell></RevealProvider>
      </body>
    </html>
  );
}
