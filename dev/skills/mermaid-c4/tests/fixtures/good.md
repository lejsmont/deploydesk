# A document with one good diagram

```mermaid
---
title: Minimal but correct
---
flowchart LR
  accDescr: A person calls a service which reads a store.
  u(["<b>Reader</b><br><i>[Person]</i><br>Asks a question."])
  s["<b>Service</b><br><i>[FastAPI]</i><br>Answers it."]
  d[("<b>Store</b><br><i>[Postgres]</i><br>Holds the answers.")]
  u -- "Asks a question<br><i>[HTTPS]</i>" --> s
  s -- "Reads rows" --> d
  classDef person fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  class u person
  class s container
  class d datastore
```
