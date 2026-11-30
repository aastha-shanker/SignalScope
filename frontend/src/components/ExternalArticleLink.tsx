import type { ReactNode } from "react";
import { safeExternalUrl } from "./externalUrl";

export function ExternalArticleLink({
  href,
  className,
  children,
}: {
  href: string;
  className?: string;
  children: ReactNode;
}) {
  const safeHref = safeExternalUrl(href);
  return safeHref ? (
    <a href={safeHref} target="_blank" rel="noopener noreferrer" className={className}>
      {children}
    </a>
  ) : (
    <span className={className}>{children}</span>
  );
}
