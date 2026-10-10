# JQL örnekleri

| İstek | JQL |
|---|---|
| Son bir haftada açılan hatalar | `project = SCRUM AND issuetype = Bug AND created >= -7d ORDER BY created DESC` |
| Bana atanmış açık işler | `assignee = currentUser() AND statusCategory != Done ORDER BY priority DESC` |
| Bu ay kapanan kayıtlar | `project = SCRUM AND statusCategory = Done AND resolved >= startOfMonth() ORDER BY resolved DESC` |
| Atanmamış yüksek öncelikliler | `project = SCRUM AND assignee is EMPTY AND priority in (High, Highest)` |
| "ödeme" geçen kayıtlar | `project = SCRUM AND text ~ "ödeme" ORDER BY updated DESC` |
| Açık sprintteki işler | `project = SCRUM AND sprint in openSprints() ORDER BY rank` |
| 30 gündür güncellenmeyen açık kayıtlar | `project = SCRUM AND statusCategory != Done AND updated <= -30d ORDER BY updated ASC` |
| Geçen ay açılanlar | `project = SCRUM AND created >= startOfMonth(-1) AND created < startOfMonth() ORDER BY created DESC` |
