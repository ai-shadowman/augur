import { DocumentTitle } from '@openshift-console/dynamic-plugin-sdk';
import {
  Alert,
  AlertActionLink,
  Button,
  EmptyState,
  EmptyStateBody,
  PageSection,
  Spinner,
} from '@patternfly/react-core';
import { ExternalLinkAltIcon } from '@patternfly/react-icons';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';

import './code-understanding.css';

type PluginConfig = {
  appUrl?: string;
};

const CONFIG_URL = '/api/plugins/code-understanding-console/config.json';
const DEFAULT_BACKEND_URL = '/api/proxy/plugin/code-understanding-console/backend/';

function detectHostTheme(): 'dark' | 'light' {
  const root = document.documentElement;
  if (
    root.classList.contains('pf-v6-theme-dark') ||
    root.classList.contains('pf-v5-theme-dark') ||
    root.classList.contains('pf-theme-dark')
  ) {
    return 'dark';
  }
  return 'light';
}

function normalizeAppUrl(rawUrl?: string): string {
  const trimmed = (rawUrl || '').trim();
  if (!trimmed || trimmed.includes('code-understanding-plugin-api')) {
    return DEFAULT_BACKEND_URL;
  }
  return trimmed.endsWith('/') ? trimmed : `${trimmed}/`;
}

function escapeHtmlAttr(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

// OpenShift Console's /api/proxy/* injects "Content-Security-Policy: sandbox" on responses,
// which blocks scripts and forces an opaque null origin when navigated to directly via <iframe src>.
// Loading the HTML via fetch() into <iframe srcDoc> keeps the Console origin so same-origin
// static assets and /api/* calls carry the session cookie and execute cleanly.
function prepareSrcDoc(rawHtml: string, proxyPath: string, hostTheme: 'dark' | 'light'): string {
  const baseHref = escapeHtmlAttr(new URL(proxyPath, window.location.origin).href);
  const baseTag = `<base href="${baseHref}" />`;
  let html = /<head(\s[^>]*)?>/i.test(rawHtml)
    ? rawHtml.replace(/<head(\s[^>]*)?>/i, (match) => `${match}\n  ${baseTag}`)
    : `${baseTag}\n${rawHtml}`;

  html = /<html(\s[^>]*)?>/i.test(html)
    ? html.replace(/<html(\s[^>]*)?>/i, (match) =>
        match.includes('data-host-theme=')
          ? match
          : match.replace(/>$/, ` data-host-theme="${hostTheme}">`),
      )
    : html;

  const nonce = document.querySelector('script[nonce]')?.getAttribute('nonce') || '';
  if (nonce) {
    const safeNonce = escapeHtmlAttr(nonce);
    html = html
      .replace(/<script(?![^>]*\bnonce=)/gi, `<script nonce="${safeNonce}"`)
      .replace(/<style(?![^>]*\bnonce=)/gi, `<style nonce="${safeNonce}"`);
  }
  return html;
}

const CodeUnderstandingPage = () => {
  const { t } = useTranslation('plugin__code-understanding-console');
  const [appUrl, setAppUrl] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState<number>(() => Date.now());
  const [srcDoc, setSrcDoc] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [hostTheme, setHostTheme] = useState<'dark' | 'light'>(() => detectHostTheme());
  const frameRef = useRef<HTMLIFrameElement | null>(null);

  useEffect(() => {
    const syncTheme = () => {
      const next = detectHostTheme();
      setHostTheme(next);
      try {
        frameRef.current?.contentWindow?.postMessage(
          { type: 'cu-theme', theme: next },
          window.location.origin,
        );
      } catch {
        // Cross-origin external iframe ignores postMessage sync
      }
    };
    const observer = new MutationObserver(syncTheme);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetch(`${CONFIG_URL}?_t=${Date.now()}`, { cache: 'no-store' })
      .then((response) => {
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }
        return response.json() as Promise<PluginConfig>;
      })
      .then((config) => {
        if (!cancelled) {
          setAppUrl(normalizeAppUrl(config.appUrl));
        }
      })
      .catch(() => {
        if (!cancelled) {
          setAppUrl(DEFAULT_BACKEND_URL);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      if (event.origin === window.location.origin && event.data?.type === 'cu-reload') {
        setReloadKey(Date.now());
      }
    };
    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, []);

  const isProxyBackend = Boolean(appUrl && appUrl.startsWith('/api/proxy/'));

  useEffect(() => {
    if (!appUrl || !isProxyBackend) {
      setSrcDoc(null);
      setLoadError(null);
      return;
    }
    let cancelled = false;
    setLoadError(null);
    const sep = appUrl.includes('?') ? '&' : '?';
    fetch(`${appUrl}${sep}_t=${reloadKey}`, {
      credentials: 'same-origin',
      cache: 'no-store',
    })
      .then((response) => {
        if (!response.ok) {
          throw new Error(`HTTP ${response.status} ${response.statusText}`.trim());
        }
        return response.text();
      })
      .then((html) => {
        if (!cancelled) {
          setSrcDoc(prepareSrcDoc(html, appUrl, detectHostTheme()));
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : String(err));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [appUrl, isProxyBackend, reloadKey]);

  const externalIframeSrc =
    appUrl && !isProxyBackend
      ? `${appUrl}${appUrl.includes('?') ? '&' : '?'}_t=${reloadKey}`
      : null;

  const newTabHref = isProxyBackend ? '/code-understanding' : appUrl || '/code-understanding';
  const isLoading = !appUrl || (isProxyBackend && !srcDoc && !loadError);

  const onFrameLoad = () => {
    try {
      frameRef.current?.contentWindow?.postMessage(
        { type: 'cu-theme', theme: hostTheme },
        window.location.origin,
      );
    } catch {
      // Ignore cross-origin external frame
    }
  };

  return (
    <>
      <DocumentTitle>{t('Code Understanding')}</DocumentTitle>
      <PageSection padding={{ default: 'noPadding' }} isFilled className="cu-console-page">
        {isLoading && (
          <EmptyState titleText={t('Loading Code Understanding')} headingLevel="h2" icon={Spinner}>
            <EmptyStateBody>{t('Connecting to the AUGUR console backend…')}</EmptyStateBody>
          </EmptyState>
        )}
        {loadError && (
          <div className="cu-console-error">
            <Alert
              variant="danger"
              isInline
              title={t('Could not load the Code Understanding console URL.')}
              actionLinks={
                <AlertActionLink onClick={() => setReloadKey(Date.now())}>
                  {t('Retry')}
                </AlertActionLink>
              }
            >
              {loadError}
            </Alert>
          </div>
        )}
        {!isLoading && !loadError && (
          <>
            <div className="cu-console-toolbar">
              <Button
                component="a"
                href={newTabHref}
                target="_blank"
                rel="noopener noreferrer"
                variant="link"
                isInline
                icon={<ExternalLinkAltIcon />}
              >
                {t('Open in new tab')}
              </Button>
            </div>
            {isProxyBackend && srcDoc ? (
              <iframe
                ref={frameRef}
                key={reloadKey}
                className="cu-console-frame"
                title={t('Code Understanding')}
                srcDoc={srcDoc}
                onLoad={onFrameLoad}
                allow="clipboard-read; clipboard-write"
              />
            ) : (
              externalIframeSrc && (
                <iframe
                  ref={frameRef}
                  key={reloadKey}
                  className="cu-console-frame"
                  title={t('Code Understanding')}
                  src={externalIframeSrc}
                  onLoad={onFrameLoad}
                  allow="clipboard-read; clipboard-write"
                />
              )
            )}
          </>
        )}
      </PageSection>
    </>
  );
};

export default CodeUnderstandingPage;
