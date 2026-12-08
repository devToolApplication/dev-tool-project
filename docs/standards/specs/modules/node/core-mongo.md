# Spec package: `core-mongo` (Node.js)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec Node mục B.4.6

## 1. Trách nhiệm

Kết nối MongoDB và auditing dùng chung, khớp với `core-mongo` Java.

## 2. Cấu trúc

```text
src/
├── config/MongoProperties.ts
├── connection/MongoConnection.ts
├── connection/MongoConnectionFactory.ts
├── audit/AuditableEntity.ts
├── audit/AuditFields.ts
└── index.ts
```

## 3. API

```ts
export interface MongoConnection {
  readonly client: MongoClient;
  readonly db: Db;
  close(): Promise<void>;
}

export interface Auditable {          // dùng trong code, camelCase
  createdAt: Date;
  updatedAt: Date;
  createdBy: string;
  updatedBy: string;
}

// Entity có _id nghiệp vụ (ví dụ ID ghép dạng chuỗi) dùng audit fields
// độc lập và khai báo _id riêng; không phụ thuộc ObjectId của AuditableEntity.

export const AUDIT_FIELD_NAMES = {    // tên field trong Mongo, giống Java
  createdAt: 'created_at',
  updatedAt: 'updated_at',
  createdBy: 'created_by',
  updatedBy: 'updated_by',
} as const;
```

## 4. Hành vi

- `connectMongo(config)`: mở pool, ping khi cần cho readiness. Lỗi thì đóng resource đã mở rồi ném lại.
- Validate URI, tên DB, timeout, pool size. Không log URI có credential. Không fallback in-memory; test dùng repository fake ở service.
- `AuditFields.forCreate(actor, now)` và `forUpdate(actor, now)`: update không đụng `created_*`. Job nền dùng actor `service-account-<APP_NAME>`, khớp `AuditorAware` Java.
- Date lưu BSON Date UTC; API serialize bằng `TimeUtils.formatInstant`.
- Field nghiệp vụ dùng camelCase. Collection đã có từ service Java thì giữ đúng tên field.
- Repository, collection, index, filter, migration thuộc service.
- Transaction: service quyết định boundary, truyền session rõ ràng; không gọi HTTP trong transaction.

## 5. Kiểm thử bắt buộc

- `created_*` không đổi khi update.
- Actor job nền đúng dạng `service-account-<name>`.
- Lỗi kết nối không để lại connection mở.
