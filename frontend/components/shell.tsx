'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from 'react';
import { Bike, ChartNoAxesCombined, Clock3, History, Info, LayoutDashboard, Menu, Network, TrendingUp, X } from 'lucide-react';

const navigation = [
  { href: '/', title: 'Overview', icon: LayoutDashboard },
  { href: '/forecast', title: 'Forecast', icon: Clock3 },
  { href: '/analytics', title: 'Analytics', icon: ChartNoAxesCombined },
  { href: '/models', title: 'Model Performance', icon: TrendingUp },
  { href: '/explainability', title: 'Explainability', icon: Network },
  { href: '/history', title: 'History', icon: History },
  { href: '/about', title: 'About', icon: Info },
] as const;

function Brand({ onClick }: { onClick?: () => void }) {
  return (
    <Link href="/" className="brand" onClick={onClick}>
      <span className="brand-mark"><Bike size={22} aria-hidden="true" /></span>
      <span>BikeFlow</span>
    </Link>
  );
}

function Navigation({ pathname, onNavigate }: { pathname: string; onNavigate?: (href: string) => void }) {
  return (
    <nav className="side-nav" aria-label="Primary">
      {navigation.map(({ href, title, icon: Icon }) => (
        <Link key={href} href={href} aria-current={pathname === href ? 'page' : undefined}
          onClick={() => onNavigate?.(href)}>
          <Icon size={19} aria-hidden="true" /><span>{title}</span>
        </Link>
      ))}
    </nav>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const title = navigation.find(item => item.href === pathname)?.title ?? 'Page unavailable';
  const previous = useRef(pathname);
  const heading = useRef<HTMLHeadingElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const drawer = useRef<HTMLDialogElement>(null);
  const moving = useRef(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (previous.current === pathname) return;
    previous.current = pathname;
    heading.current?.focus({ preventScroll: true });
  }, [pathname]);

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 1024px)');
    const onChange = () => { if (desktop.matches) drawer.current?.close(); };
    desktop.addEventListener('change', onChange);
    return () => desktop.removeEventListener('change', onChange);
  }, []);

  function openMenu() {
    moving.current = false;
    drawer.current?.showModal();
    setOpen(true);
  }

  function navigate(href: string) {
    moving.current = href !== pathname;
    drawer.current?.close();
  }

  function wrapDrawerFocus(event: KeyboardEvent<HTMLDialogElement>) {
    if (event.key !== 'Tab') return;
    const targets = event.currentTarget.querySelectorAll<HTMLElement>('a[href], button:not(:disabled)');
    const first = targets.item(0);
    const last = targets.item(targets.length - 1);
    if (!first || !last) return;
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  return (
    <div className="workspace">
      <a href="#main-content" className="skip-link">Skip to content</a>
      <aside className="side-panel">
        <div className="side-brand"><Brand /></div>
        <Navigation pathname={pathname} />
        <div className="side-source"><span aria-hidden="true" />Capital Bikeshare</div>
      </aside>
      <header className="mobile-bar">
        <Brand />
        <button ref={trigger} type="button" className="icon-button" aria-label="Open navigation" aria-expanded={open}
          aria-haspopup="dialog" aria-controls="mobile-navigation" onClick={openMenu}>
          <Menu size={23} aria-hidden="true" />
        </button>
      </header>
      <dialog ref={drawer} id="mobile-navigation" className="drawer" aria-label="BikeFlow navigation"
        onKeyDown={wrapDrawerFocus}
        onClose={() => { setOpen(false); if (!moving.current) trigger.current?.focus(); }}
        onClick={event => { if (event.target === event.currentTarget) drawer.current?.close(); }}>
        <div className="drawer-body">
          <div className="drawer-header">
            <Brand onClick={() => navigate('/')} />
            <button autoFocus type="button" className="icon-button" aria-label="Close navigation" onClick={() => drawer.current?.close()}>
              <X size={23} aria-hidden="true" />
            </button>
          </div>
          <Navigation pathname={pathname} onNavigate={navigate} />
        </div>
      </dialog>
      <main id="main-content" tabIndex={-1} className="main-content">
        <div className="page-heading">
          <h1 ref={heading} tabIndex={-1}>{title}</h1>
          <span className="replay-badge"><Clock3 size={15} aria-hidden="true" /> Historical replay, 2011-2012</span>
        </div>
        {children}
      </main>
    </div>
  );
}
