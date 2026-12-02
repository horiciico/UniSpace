# Inventar de Teren — Săli ULBS

Acest document centralizează dotările și regulile de acces colectate din teren pentru sălile incluse în **UniSpace**. Datele structurate pentru seeder se află în `rooms_inventory.json`.

## Tabel sumar

| Cod | Facultate | Locuri | PC-uri | Proiector | Table | Acces |
| :--- | :--- | :---: | :---: | :---: | :--- | :--- |
| **IE101** | Facultatea de Inginerie | 72 | 0 | Da | Tablă neagră | Mereu deschisă |
| **IE102** | Facultatea de Inginerie | 72 | 0 | Da | Tablă neagră | Mereu deschisă |
| **IE002** | Facultatea de Inginerie | 15 | 10 | Da | Tablă albă | Cheie de la portar |
| **IE003** | Facultatea de Inginerie | 20 | 14 | Da | Tablă albă | Cheie de la portar |
| **IE005** | Facultatea de Inginerie | 30 | 31 | Da | Tablă albă, Tablă smart | Cheie de la portar |
| **IE206** | Facultatea de Inginerie | 15 | 15 | Da | Tablă albă | *Nespecificat* |
| **IE305** | Facultatea de Inginerie | 15 | 15 | Da | Tablă albă, Tablă smart | Cheie de la portar |
| **A0** | Facultatea de Științe Socio-Umane | 147 | 0 | Da | Tablă albă, Tablă smart | Cheie de la portar |
| **B1** | Facultatea de Științe Socio-Umane | 151 | 0 | Da | Tablă albă, Tablă smart | Cheie de la portar |
| **C1** | Facultatea de Științe Socio-Umane | 151 | 0 | Da | Tablă albă, Tablă smart | Cheie de la portar |

## Convenții folosite în `rooms_inventory.json`

* **`boards`**: listă cu valorile posibile `blackboard`, `whiteboard`, `smartboard`.
* **`access_type`**:
  * `always_open` — sala este mereu deschisă;
  * `porter_key` — cheia se ridică de la portar;
  * `null` — informație lipsă (de verificat în teren).

## Note de verificare

* **IE206**: lipsește informația despre tipul de acces (lăsat `null` în JSON — probabil `porter_key`, având 15 PC-uri).
* La rularea seeder-ului, potrivirea sălilor trebuie făcută prin `UPSERT` / `UPDATE` după codul sălii din orarul ULBS pentru a evita duplicatele.
* **Locuri**: for IE002, IE005, B1 and C1 the capacity is the one the ULBS API returns (15, 30, 151, 151); the inventory counted 16, 31, 147, 147. The seeder never changes a capacity that exists.
* **IE005**: 31 PC-uri for 30 de locuri (as counted in the field).
