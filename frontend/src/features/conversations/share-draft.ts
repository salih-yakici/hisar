/** Paylaş penceresinin taslağı (PPY): kayıtlı listeyle fark ve çakışmada güncel listeye taşıma. */
import type { ProjectShares, ShareLevel } from "./api"

export type ShareDraft = Omit<ProjectShares, "version">
export type ShareSubject = { user_id: string; email: string } | { path: string }

type Entry = { level: ShareLevel }
type Same<T> = (a: T, b: T) => boolean

const sameUser: Same<{ user_id: string }> = (a, b) => a.user_id === b.user_id
const sameGroup: Same<{ path: string }> = (a, b) => a.path === b.path
/** `a`'da olup `b`'de olmayanlar */
const minus = <T>(a: T[], b: T[], same: Same<T>) => a.filter((x) => !b.some((y) => same(x, y)))

export const draftOf = ({ users, groups, everyone }: ProjectShares): ShareDraft => ({ users, groups, everyone })

/** Kayıtlı listede olmayan satır ("yeni eklendi"). */
export const isNew = (base: ShareDraft, subject: ShareSubject) => !has(base, subject)

/** Kişi ya da departman listede mi. */
export const has = (draft: ShareDraft, subject: ShareSubject) =>
  "path" in subject ? draft.groups.some((g) => sameGroup(g, subject)) : draft.users.some((u) => sameUser(u, subject))

/** Yeni eklenen görüntüleyebilir başlar. */
export const added = (draft: ShareDraft, subject: ShareSubject): ShareDraft =>
  has(draft, subject)
    ? draft
    : "path" in subject
      ? { ...draft, groups: [...draft.groups, { path: subject.path, level: "view" }] }
      : { ...draft, users: [...draft.users, { ...subject, level: "view" }] }

/** Kaydedince erişimi kalkanlar; onay bunlar için istenir. */
export const removedFrom = (base: ShareDraft, draft: ShareDraft) => ({
  users: minus(base.users, draft.users, sameUser),
  groups: minus(base.groups, draft.groups, sameGroup),
  org: base.everyone && !draft.everyone,
})

const changed = <T extends Entry>(base: T[], next: T[], same: Same<T>) =>
  base.length !== next.length || next.some((x) => !base.some((y) => same(x, y) && x.level === y.level))

export const isDirty = (base: ShareDraft, draft: ShareDraft) =>
  base.everyone !== draft.everyone ||
  changed(base.users, draft.users, sameUser) ||
  changed(base.groups, draft.groups, sameGroup)

/** Yalnızca kişinin yaptığı değişiklikler güncel listeye uygulanır: bu sırada ayrılan geri eklenmez. */
function rebased<T extends Entry>(mine: T[], base: T[], latest: T[], same: Same<T>): T[] {
  const gone = minus(base, mine, same)
  const kept = minus(latest, gone, same).map((row) => {
    const own = mine.find((x) => same(x, row))
    const before = base.find((x) => same(x, row))
    return own && own.level !== before?.level ? { ...row, level: own.level } : row
  })
  return [...kept, ...minus(minus(mine, base, same), latest, same)]
}

export const rebaseShares = (mine: ShareDraft, base: ShareDraft, latest: ShareDraft): ShareDraft => ({
  users: rebased(mine.users, base.users, latest.users, sameUser),
  groups: rebased(mine.groups, base.groups, latest.groups, sameGroup),
  everyone: mine.everyone === base.everyone ? latest.everyone : mine.everyone,
})

/** İstek gövdesi: e-posta gitmez, satırların sırası ekrandaki gibi (422 ayrıntısı `users.<i>` buna göre). */
export const sharesBody = (draft: ShareDraft, version: number) => ({
  version,
  users: draft.users.map(({ user_id, level }) => ({ user_id, level })),
  groups: draft.groups.map(({ path, level }) => ({ path, level })),
  everyone: draft.everyone,
})
