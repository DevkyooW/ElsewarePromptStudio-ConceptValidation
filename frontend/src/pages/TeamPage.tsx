import { FormEvent, useEffect, useMemo, useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { createUser, deleteUser, issuePasswordResetToken, issueRegistrationToken, listPasswordResetTokens, listUsers, revokePasswordResetToken, updateUser, type PasswordResetToken } from "@/api/users";
import { updateMyNickname, type User } from "@/api/auth";
import { useAuthStore } from "@/stores/authStore";
import { useLanguage } from "@/i18n/LanguageProvider";
import { listImageQuotaApplications, listImageQuotas, reviewImageQuotaApplication, updateImageQuotas, type ImageQuotaApplication, type ImageQuotaStatus, type QuotaWindow } from "@/api/imageQuotas";

const emptyDraft = {
  email: "",
  nickname: "",
  password: "",
  role: "member" as User["role"],
  status: "active" as User["status"],
  group: "",
  managed_user_ids: [] as string[],
  managed_groups: "",
  registration_token_quota: 0,
};
type TokenIssue = { type: "registration" | "password_reset"; target?: User };

export function TeamPage() {
  const { t } = useLanguage();
  const { user, setUser } = useAuthStore();
  const [users, setUsers] = useState<User[]>([]);
  const [tokens, setTokens] = useState<PasswordResetToken[]>([]);
  const [quotas, setQuotas] = useState<ImageQuotaStatus[]>([]);
  const [quotaTargets, setQuotaTargets] = useState<string[] | null>(null);
  const [selectedQuotaUsers, setSelectedQuotaUsers] = useState<string[]>([]);
  const [quotaApplications, setQuotaApplications] = useState<ImageQuotaApplication[]>([]);
  const [editing, setEditing] = useState<User | null>(null);
  const [creating, setCreating] = useState(false);
  const [issuing, setIssuing] = useState<TokenIssue | null>(null);
  const [revealedToken, setRevealedToken] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [tokenType, setTokenType] = useState<"all" | "registration" | "password_reset">("all");
  const [error, setError] = useState<string | null>(null);
  async function load() {
    if (user?.role !== "admin") return;
    const [accounts, issued, quotaList, applications] = await Promise.all([listUsers(), listPasswordResetTokens(), listImageQuotas(), listImageQuotaApplications()]);
    setUsers(accounts);
    setTokens(issued);
    setQuotas(quotaList);
    setQuotaApplications(applications);
  }
  useEffect(() => {
    load().catch((err: any) => setError(err.response?.data?.detail || t("Unable to load user management")));
  }, [user?.role]);
  async function revoke(token: string) {
    try {
      await revokePasswordResetToken(token);
      await load();
    } catch (err: any) {
      setError(err.response?.data?.detail || t("Unable to revoke reset token"));
    }
  }
  async function remove(account: User) {
    if (!window.confirm(t("Delete user {name}?", { name: account.nickname }))) return;
    try {
      await deleteUser(account.user_id);
      await load();
    } catch (err: any) {
      setError(err.response?.data?.detail || t("Unable to delete user"));
    }
  }
  const visibleTokens = useMemo(
    () =>
      tokens.filter((token) => {
        const target = users.find((item) => item.user_id === token.user_id);
        const issuer = users.find((item) => item.user_id === token.issued_by);
        return (tokenType === "all" || token.token_type === tokenType) && `${token.token_id} ${target?.nickname || ""} ${issuer?.nickname || token.issued_by}`.toLowerCase().includes(query.toLowerCase());
      }),
    [tokens, users, query, tokenType],
  );
  if (user?.role !== "admin")
    return (
      <div className="space-y-6">
        <ProfileSettings user={user} onUpdated={setUser} />
        <Card>
          <CardContent className="py-12 text-center text-sm text-muted-foreground">{t("Team administration is available to administrators.")}</CardContent>
        </Card>
      </div>
    );
  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">{t("User management")}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{t("Manage accounts, administrator scopes, and password reset keys.")}</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setIssuing({ type: "registration" })}>
            {t("Create registration token")}
          </Button>
          {user.is_system_admin && <Button onClick={() => setCreating(true)}>{t("Create account")}</Button>}
        </div>
      </section>
      <ProfileSettings user={user} onUpdated={setUser} />
      {error && <div className="border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</div>}
      <Card>
        <CardHeader>
          <CardTitle>{t("Accounts")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {users.map((account) => (
            <div key={account.user_id} className="flex flex-wrap items-center justify-between gap-3 border p-3">
              <div className="flex items-start gap-3">
                <input className="mt-1" type="checkbox" checked={selectedQuotaUsers.includes(account.user_id)} onChange={(e) => setSelectedQuotaUsers((ids) => (e.target.checked ? [...ids, account.user_id] : ids.filter((id) => id !== account.user_id)))} />
                <div>
                  <b>{account.nickname}</b>
                  <p className="text-sm text-muted-foreground">
                    {account.username} · {account.email}
                    {account.role === "admin" && !account.is_system_admin ? ` · ${t("Registration token quota")}: ${account.registration_token_quota}` : ""}
                  </p>
                  <QuotaSummary quota={quotas.find((item) => item.user_id === account.user_id)} />
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <Badge variant={account.is_system_admin ? "brand" : "secondary"}>{t(account.is_system_admin ? "System administrator" : account.role)}</Badge>
                <Button size="sm" variant="outline" onClick={() => setQuotaTargets([account.user_id])}>
                  {t("Image quota")}
                </Button>
                {!account.is_system_admin && account.user_id !== user.user_id && (
                  <>
                    <Button size="sm" variant="outline" onClick={() => setEditing(account)}>
                      {t("Edit")}
                    </Button>
                    {user.is_system_admin && (
                      <Button size="sm" variant="outline" onClick={() => remove(account)}>
                        {t("Delete")}
                      </Button>
                    )}
                  </>
                )}
              </div>
            </div>
          ))}
          <div className="flex justify-end pt-2">
            <Button disabled={!selectedQuotaUsers.length} onClick={() => setQuotaTargets(selectedQuotaUsers)}>
              {t("Set quota for selected accounts")}
            </Button>
          </div>
        </CardContent>
      </Card>
      <QuotaApplicationsCard
        applications={quotaApplications}
        users={users}
        onReview={async (application, approved) => {
          try {
            await reviewImageQuotaApplication(application.application_id, approved, approved ? application.requested_amount : undefined);
            await load();
          } catch (err: any) {
            setError(err.response?.data?.detail || t("Unable to review quota application"));
          }
        }}
      />
      <Card>
        <CardHeader>
          <CardTitle>{t("Token management")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap gap-2">
            <Input className="max-w-sm" value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t("Search tokens")} />
            <select className="h-10 border bg-background px-3 text-sm" value={tokenType} onChange={(event) => setTokenType(event.target.value as typeof tokenType)}>
              <option value="all">{t("All token types")}</option>
              <option value="registration">{t("Registration")}</option>
              <option value="password_reset">{t("Password reset")}</option>
            </select>
          </div>
          {visibleTokens.length === 0 ? <p className="text-sm text-muted-foreground">{t("No tokens found.")}</p> : visibleTokens.map((token) => <TokenRow key={token.token_id} token={token} users={users} onRevoke={revoke} />)}
        </CardContent>
      </Card>
      {quotaTargets && (
        <QuotaDialog
          userIds={quotaTargets}
          initial={quotaTargets.length === 1 ? quotas.find((item) => item.user_id === quotaTargets[0]) : undefined}
          onClose={() => setQuotaTargets(null)}
          onSaved={async () => {
            setQuotaTargets(null);
            setSelectedQuotaUsers([]);
            await load();
          }}
        />
      )}
      {(creating || editing) && (
        <UserDialog
          user={editing}
          users={users}
          isSystemAdmin={Boolean(user.is_system_admin)}
          onClose={() => {
            setCreating(false);
            setEditing(null);
          }}
          onSaved={async () => {
            setCreating(false);
            setEditing(null);
            await load();
          }}
          onPasswordToken={(target) => setIssuing({ type: "password_reset", target })}
        />
      )}
      {issuing && (
        <TokenIssueDialog
          issue={issuing}
          onClose={() => setIssuing(null)}
          onIssued={async (expiresAt) => {
            const token = issuing.type === "registration" ? await issueRegistrationToken(expiresAt) : await issuePasswordResetToken(issuing.target!.user_id, expiresAt);
            setRevealedToken(token.token || null);
            setIssuing(null);
            await load();
          }}
        />
      )}
      {revealedToken && <TokenDialog token={revealedToken} onClose={() => setRevealedToken(null)} />}
    </div>
  );
}
const quotaWindows: QuotaWindow[] = ["five_hour", "day", "week", "month", "total"];
function QuotaSummary({ quota }: { quota?: ImageQuotaStatus }) {
  const { t } = useLanguage();
  if (!quota || quota.unlimited)
    return (
      <p className="mt-1 text-xs text-muted-foreground">
        {t("Image quota")}: {t("Unlimited")}
      </p>
    );
  return <p className="mt-1 text-xs text-primary">{quota.rules.map((rule) => `${t(rule.window)} ${rule.used}/${rule.limit}`).join(" · ")}</p>;
}
function QuotaApplicationsCard({ applications, users, onReview }: { applications: ImageQuotaApplication[]; users: User[]; onReview: (application: ImageQuotaApplication, approved: boolean) => Promise<void> }) {
  const { t } = useLanguage();
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("Quota applications")}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-2">
        {applications.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("No quota applications.")}</p>
        ) : (
          applications.map((application) => {
            const applicant = users.find((item) => item.user_id === application.user_id);
            return (
              <div key={application.application_id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3">
                <div>
                  <b>{applicant?.nickname || application.user_id}</b>
                  <p className="text-sm text-muted-foreground">
                    {t("Requested {count} images", { count: application.requested_amount })} · {new Date(application.created_at).toLocaleString()} · {t(application.status)}
                  </p>
                </div>
                {application.status === "pending" && (
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => onReview(application, true)}>
                      {t("Approve")}
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => onReview(application, false)}>
                      {t("Reject")}
                    </Button>
                  </div>
                )}
              </div>
            );
          })
        )}
      </CardContent>
    </Card>
  );
}
function QuotaDialog({ userIds, initial, onClose, onSaved }: { userIds: string[]; initial?: ImageQuotaStatus; onClose: () => void; onSaved: () => Promise<void> }) {
  const { t } = useLanguage();
  const [rules, setRules] = useState<Array<{ window: QuotaWindow; limit: number }>>(initial?.rules.map(({ window, limit }) => ({ window, limit })) || []);
  const [reset, setReset] = useState(false);
  const [error, setError] = useState("");
  function toggle(window: QuotaWindow, checked: boolean) {
    setRules((items) => (checked ? [...items.filter((x) => x.window !== window), { window, limit: 10 }] : items.filter((x) => x.window !== window)));
  }
  return (
    <Modal title={t("Image generation quota")} onClose={onClose}>
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            await updateImageQuotas(userIds, rules, reset);
            await onSaved();
          } catch (err: any) {
            setError(err.response?.data?.detail || t("Unable to save quota"));
          }
        }}
      >
        {error && <p className="text-sm text-destructive">{error}</p>}
        <p className="text-sm text-muted-foreground">{t("Rules coexist and all limits must be satisfied. Requested image count is deducted when a task is queued.")}</p>
        {quotaWindows.map((window) => {
          const rule = rules.find((x) => x.window === window);
          return (
            <div key={window} className="flex items-center gap-3 rounded-lg border p-3">
              <input type="checkbox" checked={Boolean(rule)} onChange={(e) => toggle(window, e.target.checked)} />
              <span className="flex-1 text-sm font-medium">{t(window)}</span>
              {rule && <Input className="w-28" type="number" min="1" max="1000000" value={rule.limit} onChange={(e) => setRules((items) => items.map((x) => (x.window === window ? { ...x, limit: Number(e.target.value) } : x)))} />}
            </div>
          );
        })}
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={reset} onChange={(e) => setReset(e.target.checked)} />
          {t("Reset used quota for selected accounts")}
        </label>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            {t("Cancel")}
          </Button>
          <Button>{t("Save")}</Button>
        </div>
      </form>
    </Modal>
  );
}
function TokenRow({ token, users, onRevoke }: { token: PasswordResetToken; users: User[]; onRevoke: (id: string) => void }) {
  const { t } = useLanguage();
  const target = users.find((item) => item.user_id === token.user_id);
  const issuer = users.find((item) => item.user_id === token.issued_by);
  const state = token.used_at ? t("Used") : token.revoked_at ? t("Revoked") : new Date(token.expires_at) < new Date() ? t("Expired") : t("Active");
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border p-3 text-sm">
      <div>
        <b>{t(token.token_type === "registration" ? "Registration" : "Password reset")}</b>
        <p className="text-muted-foreground">
          {target?.nickname || t("Open registration")} · {t("Issued by")} {issuer?.nickname || token.issued_by} · {new Date(token.created_at).toLocaleString()} · {state}
        </p>
      </div>
      {state === t("Active") && (
        <Button size="sm" variant="outline" onClick={() => onRevoke(token.token_id)}>
          {t("Revoke")}
        </Button>
      )}
    </div>
  );
}
function UserDialog({ user, users, isSystemAdmin, onClose, onSaved, onPasswordToken }: { user: User | null; users: User[]; isSystemAdmin: boolean; onClose: () => void; onSaved: () => Promise<void>; onPasswordToken: (user: User) => void }) {
  const { t } = useLanguage();
  const [draft, setDraft] = useState(
    user
      ? {
          email: user.email,
          nickname: user.nickname,
          password: "",
          role: user.role,
          status: user.status,
          group: user.group || "",
          managed_user_ids: user.managed_user_ids || [],
          managed_groups: (user.managed_groups || []).join(", "),
          registration_token_quota: user.registration_token_quota || 0,
        }
      : emptyDraft,
  );
  const [error, setError] = useState<string | null>(null);
  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      if (user)
        await updateUser(user.user_id, {
          nickname: draft.nickname,
          password: draft.password || undefined,
          status: draft.status,
          ...(isSystemAdmin
            ? {
                role: draft.role,
                group: draft.group,
                managed_user_ids: draft.managed_user_ids,
                managed_groups: draft.managed_groups
                  .split(",")
                  .map((x) => x.trim())
                  .filter(Boolean),
                registration_token_quota: draft.registration_token_quota,
              }
            : {}),
        });
      else
        await createUser({
          email: draft.email,
          name: draft.nickname,
          nickname: draft.nickname,
          password: draft.password,
          role: draft.role,
          group: draft.group,
        });
      await onSaved();
    } catch (err: any) {
      setError(err.response?.data?.detail || t("Unable to save user"));
    }
  }
  return (
    <Modal title={t(user ? "Edit user" : "Create account")} onClose={onClose}>
      <form className="space-y-3" onSubmit={submit}>
        {error && <p className="text-sm text-destructive">{error}</p>}
        <Field label={t("Email")}>
          <Input type="email" disabled={Boolean(user)} value={draft.email} onChange={(e) => setDraft({ ...draft, email: e.target.value })} required />
        </Field>
        <Field label={t("Nickname")}>
          <Input value={draft.nickname} onChange={(e) => setDraft({ ...draft, nickname: e.target.value })} required />
        </Field>
        <Field label={t(user ? "New password (optional)" : "Temporary password")}>
          <Input type="password" value={draft.password} onChange={(e) => setDraft({ ...draft, password: e.target.value })} required={!user} minLength={8} />
        </Field>
        {user && (
          <Button type="button" variant="outline" onClick={() => onPasswordToken(user)}>
            {t("Generate reset token")}
          </Button>
        )}
        {isSystemAdmin && !user?.is_system_admin && (
          <>
            <Field label={t("Role")}>
              <select className="h-10 w-full border bg-background px-3" value={draft.role} onChange={(e) => setDraft({ ...draft, role: e.target.value as User["role"] })}>
                <option value="member">{t("Member")}</option>
                <option value="viewer">{t("Viewer")}</option>
                <option value="admin">{t("Admin")}</option>
              </select>
            </Field>
            {draft.role === "admin" && user && (
              <Field label={t("Registration token quota")}>
                <Input
                  type="number"
                  min="0"
                  value={draft.registration_token_quota}
                  onChange={(e) =>
                    setDraft({
                      ...draft,
                      registration_token_quota: Number(e.target.value),
                    })
                  }
                />
              </Field>
            )}
          </>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            {t("Cancel")}
          </Button>
          <Button>{t("Save")}</Button>
        </div>
      </form>
    </Modal>
  );
}
function TokenIssueDialog({ issue, onClose, onIssued }: { issue: TokenIssue; onClose: () => void; onIssued: (expiresAt?: string) => Promise<void> }) {
  const { t } = useLanguage();
  const [duration, setDuration] = useState("24");
  const [custom, setCustom] = useState("");
  const [error, setError] = useState<string | null>(null);
  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      const expiresAt = duration === "custom" ? new Date(custom).toISOString() : new Date(Date.now() + Number(duration) * 3_600_000).toISOString();
      await onIssued(expiresAt);
    } catch (err: any) {
      setError(err.response?.data?.detail || t("Unable to issue token"));
    }
  }
  return (
    <Modal title={t(issue.type === "registration" ? "Create registration token" : "Generate reset token")} onClose={onClose}>
      <form className="space-y-4" onSubmit={submit}>
        {error && <p className="text-sm text-destructive">{error}</p>}
        <Field label={t("Token validity")}>
          <select className="h-10 w-full border bg-background px-3" value={duration} onChange={(e) => setDuration(e.target.value)}>
            {[
              ["1", "1 hour"],
              ["6", "6 hours"],
              ["12", "12 hours"],
              ["24", "1 day"],
              ["72", "3 days"],
              ["168", "7 days"],
              ["custom", "Custom expiry"],
            ].map(([value, label]) => (
              <option key={value} value={value}>
                {t(label)}
              </option>
            ))}
          </select>
        </Field>
        {duration === "custom" && (
          <Field label={t("Expiry date and time")}>
            <Input type="datetime-local" value={custom} onChange={(e) => setCustom(e.target.value)} required />
          </Field>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            {t("Cancel")}
          </Button>
          <Button>{t("Issue token")}</Button>
        </div>
      </form>
    </Modal>
  );
}
function TokenDialog({ token, onClose }: { token: string; onClose: () => void }) {
  const { t } = useLanguage();
  return (
    <Modal title={t("Token created")} onClose={onClose}>
      <p className="mb-3 text-sm text-muted-foreground">{t("Copy this key now. It will never be shown again.")}</p>
      <code className="block break-all border bg-muted p-3 text-center text-lg font-bold tracking-widest">{token}</code>
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="outline" onClick={() => navigator.clipboard.writeText(token)}>
          {t("Copy")}
        </Button>
        <Button onClick={onClose}>{t("Done")}</Button>
      </div>
    </Modal>
  );
}
function ProfileSettings({ user, onUpdated }: { user: User | null; onUpdated: (user: User | null) => void }) {
  const { t } = useLanguage();
  const [nickname, setNickname] = useState(user?.nickname || "");
  if (!user) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("Profile")}</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="flex gap-3"
          onSubmit={async (e) => {
            e.preventDefault();
            onUpdated(await updateMyNickname(nickname));
          }}
        >
          <Field label={t("Nickname")}>
            <Input value={nickname} onChange={(e) => setNickname(e.target.value)} disabled={user.is_system_admin} />
          </Field>
          {!user.is_system_admin && <Button>{t("Save nickname")}</Button>}
          {user.is_system_admin && <p className="self-end pb-2 text-sm text-muted-foreground">{t("System administrator nickname is protected")}</p>}
        </form>
      </CardContent>
    </Card>
  );
}
function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block space-y-1.5 text-sm font-medium">
      <span>{label}</span>
      {children}
    </label>
  );
}
function Modal({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <Card className="max-h-[90vh] w-full max-w-lg overflow-y-auto">
        <CardHeader>
          <CardTitle>{title}</CardTitle>
        </CardHeader>
        <CardContent>{children}</CardContent>
      </Card>
    </div>
  );
}
