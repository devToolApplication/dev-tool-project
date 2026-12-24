# Testcase: Ghi chú setup

Loại: `unit` · `integration` · `api-real` · `ui-real` (hai loại sau nằm trong `e2e-real/`, không mock)

Cột "File test": đường dẫn tính từ gốc repo, trong backtick. Tên test hoặc `@DisplayName` phải chứa ID (`TC-X-001` hoặc `TC_X_001`).

Trạng thái: `planned` (chưa viết code test) · `red` · `pass` · `fail` · `retired`

| ID | AC | Given / When / Then | Loại | File test | Trạng thái |
|---|---|---|---|---|---|
| TC-NOTE-001 | AC-NOTE-01 | Given a test setup with a small note list and a note owned by the authenticated OPERATOR, and GET confirms the note is present, when DELETE is called, then response is 200 with JSON envelope status 200 and no `data`, `errorCode`, or `errorMessage`; a subsequent GET no longer contains that note. | api-real | — | planned |
| TC-NOTE-002 | AC-NOTE-01 | Given the delete endpoint and an existing note owned by an authenticated OPERATOR, when the OPERATOR deletes their note, then the controller responds 200 with `status: 200` and none of `data`, `errorCode`, or `errorMessage`, and the delete service is called with the note's setup code, id, and caller. | integration | `services/trade-bot-mcrs/src/test/java/com/lamld/tradebotmcrs/modules/discussion/api/SetupNoteControllerTest.java` | pass |
| TC-NOTE-003 | AC-NOTE-02 | Given an existing note, when DELETE is called in turn by an unauthenticated caller, an authenticated VIEWER, an authenticated AI caller, and an authenticated SERVICE caller, then the respective HTTP statuses are 401, 403, 403, and 403; 401 has `errorCode: COMMON_401`, each 403 has `errorCode: COMMON_403`, and the note remains after each denied call (verified by GET or that delete service is not called). | integration | — | planned |
| TC-NOTE-004 | AC-NOTE-02 | Given an existing note owned by another OPERATOR, when an authenticated OPERATOR who is not its owner calls DELETE, then response is 403 with `errorCode: NOTE_FORBIDDEN`, GET still contains the note, the real service runs, and `deleteById` is not called. | integration | — | planned |
| TC-NOTE-005 | AC-NOTE-02 | Given a note belonging to setup B, when an authenticated OPERATOR calls DELETE for that note through setup A using the real service, then response is 404 with `errorCode: NOTE_NOT_FOUND` and GET for setup B still contains the note. | integration | — | planned |
| TC-NOTE-006 | AC-NOTE-02 | Given an authenticated OPERATOR and a note id that does not exist, when DELETE is called using the real service, then response is 404 with `errorCode: NOTE_NOT_FOUND`. | integration | — | planned |
| TC-NOTE-007 | AC-NOTE-01, AC-NOTE-02 | Given an existing note owned by an authenticated OPERATOR, when the OPERATOR deletes it twice, then the first response is 200 and the second response is 404 with `errorCode: NOTE_NOT_FOUND`. | api-real | — | planned |
| TC-NOTE-008 | AC-NOTE-01 | Given an existing note shown in the dev-tool-web Ghi chú tab, when the authenticated owner deletes it from the tab, then the note disappears from the list and no error toast is shown. | ui-real | — | planned |
| TC-NOTE-009 | AC-NOTE-01 | Given a note created by a different OPERATOR, with the caller authenticated as ADMIN, and GET shows the note before deletion, when the ADMIN deletes the note, then response is 200 with envelope status 200 and no `data`, `errorCode`, or `errorMessage`, and subsequent GET no longer contains it. | api-real | — | planned |
| TC-NOTE-010 | AC-NOTE-02 | Given an existing note and an authenticated VIEWER, when the VIEWER calls DELETE for the note, then response is 403 with errorCode: COMMON_403 and subsequent GET still contains the note. | api-real | — | planned |
