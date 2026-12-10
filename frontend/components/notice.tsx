export function Notice({ children, error = false }: { children: React.ReactNode; error?: boolean }) {
  return <div className={error ? "notice error" : "notice"} role={error ? "alert" : "status"}>{children}</div>;
}
