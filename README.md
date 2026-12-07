# Catálogo NoSQL — Aplicação com MongoDB

Aplicação web desenvolvida individualmente para demonstrar o uso do banco de dados NoSQL **MongoDB** (orientado a documentos) integrado a uma API **FastAPI** e interface web interativa. O projeto implementa operações completas de CRUD, filtros por arrays/regex, índices e pipeline de agregação.

> **Vídeo de demonstração (5 minutos):** [Assista aqui](videos/demonstracao.mp4) *(ou substitua pelo link do YouTube/Drive)*

## Objetivo

Demonstrar na prática a escolha e implementação de um banco de dados NoSQL orientado a documentos em um cenário onde os registros possuem **atributos técnicos heterogêneos** (como diferentes categorias de hardware), explorando schema flexível, documentos aninhados e consultas de agregação sem necessidade de múltiplos `JOIN`s.

## Tecnologias

| Camada | Tecnologia | Responsabilidade |
|---|---|---|
| Banco de dados | MongoDB 7 | Armazenamento de documentos BSON, índices e agregação |
| Backend | Python 3.12, FastAPI | API REST e regras de negócio |
| Driver NoSQL | PyMongo | Comunicação com o MongoDB e execução de pipelines |
| Validação | Pydantic v2 | Validação dos contratos de entrada e saída |
| Frontend | HTML5, Tailwind CSS, JS | Interface web servida pela própria API |
| Containers | Docker e Docker Compose | Orquestração dos serviços |

## Arquitetura

O ambiente local sobe dois serviços conectados em rede interna via Docker Compose:

- **api:** servidor FastAPI que disponibiliza os endpoints REST (`/api/*`), a documentação interativa (`/docs`) e a interface web (`/`).
- **mongo:** instância do MongoDB 7 com persistência em volume Docker (`mongo_data`).

## Modelagem dos Dados (Documento BSON)

Na coleção `items` do banco `catalogo_nosql`, cada registro é armazenado como um documento autossuficiente:

```json
{
  "_id": "ObjectId('6753a1b2c3d4e5f6a7b8c9d0')",
  "name": "RTX 4070 Super",
  "category": "GPU",
  "tags": ["nvidia", "ray-tracing", "12gb"],
  "specs": {
    "vram": "12GB GDDR6X",
    "tdp_watts": 220,
    "interface": "PCIe 4.0"
  },
  "active": true,
  "created_at": "2026-12-06T23:10:00+00:00",
  "updated_at": "2026-12-06T23:10:00+00:00"
}
```

### Estratégia de Índices

Na inicialização da aplicação, são criados índices na coleção `items`:
- `created_at` (decrescente) para ordenação rápida dos itens mais recentes;
- `category` e `tags` para acelerar buscas e filtros no catálogo.

## Endpoints da API

| Método | Endpoint | Descrição |
|---|---|---|
| `GET` | `/api/health` | Verifica se a API está ativa |
| `GET` | `/api/db-health` | Executa o comando `ping` no MongoDB |
| `GET` | `/api/stats` | Retorna contagem total e agrupamento por categoria (`$group`) |
| `POST` | `/api/items` | Cria um novo documento |
| `GET` | `/api/items` | Lista documentos com filtros (`q`, `category`, `tag`, `skip`, `limit`) |
| `GET` | `/api/items/{item_id}` | Busca um documento pelo `ObjectId` |
| `PATCH` | `/api/items/{item_id}` | Atualiza parcialmente um documento (`$set`) |
| `DELETE` | `/api/items/{item_id}` | Remove um documento |

## Como Executar Localmente

### Pré-requisitos
- Docker e Docker Compose instalados.

### Subir a aplicação

```bash
docker compose up --build
```

Acesse:
- **Interface Web:** `http://localhost:8000`
- **Documentação Swagger:** `http://localhost:8000/docs`

### Parar a aplicação

```bash
docker compose down
```

Para apagar também o volume de dados persistidos:

```bash
docker compose down -v
```

## Inspecionar os Dados Diretamente no MongoDB

Com os containers rodando, abra o shell do MongoDB:

```bash
docker compose exec mongo mongosh
```

Execute os comandos:

```javascript
use catalogo_nosql
db.items.find().pretty()
db.items.getIndexes()
```

## Vantagens do MongoDB Observadas no Projeto

- **Schema flexível (polimorfismo):** itens de categorias diferentes (GPU, Monitor, SSD, Periféricos) armazenam subdocumentos `specs` com estruturas distintas na mesma coleção, sem exigir alterações de DDL (`ALTER TABLE`) ou colunas nulas.
- **Documentos autossuficientes (localidade de dados):** arrays como `tags` e objetos aninhados ficam juntos no mesmo documento BSON, eliminando `JOIN`s em leituras frequentes.
- **Pipeline de agregação nativo:** o endpoint `/api/stats` utiliza `$group` e `$sort` diretamente no banco para consolidar métricas por categoria.
- **Escalabilidade horizontal nativa:** suporte embutido a *Sharding* e *Replica Sets* para distribuição de carga e alta disponibilidade.

## Desvantagens e Limitações

- **Ausência de `JOIN`s relacionais complexos:** cenários altamente normalizados com muitos relacionamentos N:N exigem desnormalização (duplicação controlada de dados) ou múltiplas consultas.
- **Maior consumo de armazenamento:** cada documento carrega os nomes de seus próprios campos no formato BSON, ocupando mais espaço em disco do que tabelas relacionais tipadas.
- **Consistência e modelagem exigem disciplina:** a liberdade de schema sem validação rígida pode gerar documentos inconsistentes ao longo do tempo se a aplicação não validar os contratos (no projeto, mitigado com Pydantic).
- **Transações multi-documento mais custosas:** embora o MongoDB suporte transações ACID, operações envolvendo vários documentos simultâneos têm custo de performance maior do que em bancos relacionais tradicionais.