// No television on a television: this engine runs on the box that is plugged into it. Nothing here opens a connection, so the engine
// needs no libcurl, whose symbols differ between Debian and LibreELEC.

#include <stdint.h>

int32_t cast_tls_connect(const uint8_t *host, uint64_t host_len, uint16_t port, int32_t timeout_ms) {
    (void)host, (void)host_len, (void)port, (void)timeout_ms;
    return -1;
}

int32_t cast_tls_send(int32_t handle, const uint8_t *buf, uint64_t len, int32_t timeout_ms) {
    (void)handle, (void)buf, (void)len, (void)timeout_ms;
    return -1;
}

int32_t cast_tls_recv_message(int32_t handle, uint8_t *buf, uint64_t cap, int32_t timeout_ms) {
    (void)handle, (void)buf, (void)cap, (void)timeout_ms;
    return -1;
}

void cast_tls_close(int32_t handle) { (void)handle; }

int32_t cast_ask_network(const uint8_t *question, uint64_t question_len, uint8_t *out, uint64_t cap, int32_t timeout_ms) {
    (void)question, (void)question_len, (void)out, (void)cap, (void)timeout_ms;
    return 0;
}
