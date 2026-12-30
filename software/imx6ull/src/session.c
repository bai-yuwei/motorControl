#include "session.h"

#include <string.h>

void imx6ull_session_init(imx6ull_session *session)
{
    if (session != NULL) {
        memset(session, 0, sizeof(*session));
        session->state = IMX6ULL_SESSION_DISCONNECTED;
    }
}

int imx6ull_session_accept_hello(imx6ull_session *session, const imx6ull_frame *request)
{
    if ((session == NULL) || (request == NULL) || (request->type != 0x01U) ||
        (request->session == 0U) || ((request->length != 0U) && (request->length != 12U))) {
        return -1;
    }
    if (request->length == 12U) {
        uint8_t min_version = request->payload[0];
        uint8_t max_version = request->payload[1];
        if ((min_version > IMX6ULL_PROTOCOL_VERSION) || (max_version < IMX6ULL_PROTOCOL_VERSION) ||
            (min_version > max_version)) {
            return -2;
        }
    }
    session->session_id = request->session;
    session->expected_sequence = request->sequence + 1U;
    session->last_sequence = request->sequence;
    session->has_last_request = 1U;
    session->has_authority = 0U;
    session->state = IMX6ULL_SESSION_STANDBY;
    return 0;
}

imx6ull_sequence_result imx6ull_session_accept_request(imx6ull_session *session,
                                                       const imx6ull_frame *request)
{
    if ((session == NULL) || (request == NULL) || (request->session != session->session_id) ||
        (session->state == IMX6ULL_SESSION_DISCONNECTED)) {
        return IMX6ULL_SEQUENCE_BAD_SESSION;
    }
    if (request->type == 0x03U) {
        session->last_sequence = request->sequence;
        session->has_last_request = 1U;
        return IMX6ULL_SEQUENCE_ACCEPT;
    }
    if (request->sequence == session->expected_sequence) {
        session->last_sequence = request->sequence;
        session->expected_sequence++;
        session->has_last_request = 1U;
        return IMX6ULL_SEQUENCE_ACCEPT;
    }
    if (session->has_last_request && (request->sequence == session->last_sequence)) {
        return IMX6ULL_SEQUENCE_REPLAY;
    }
    return IMX6ULL_SEQUENCE_GAP;
}

void imx6ull_session_disconnect(imx6ull_session *session)
{
    if (session != NULL) {
        session->state = IMX6ULL_SESSION_DISCONNECTED;
        session->session_id = 0U;
        session->expected_sequence = 0U;
        session->has_authority = 0U;
    }
}

void imx6ull_session_stop(imx6ull_session *session)
{
    if (session != NULL) {
        session->has_authority = 0U;
        if (session->state != IMX6ULL_SESSION_DISCONNECTED) {
            session->state = IMX6ULL_SESSION_STANDBY;
        }
    }
}

int imx6ull_session_authorize(imx6ull_session *session)
{
    if ((session == NULL) || (session->state != IMX6ULL_SESSION_STANDBY)) {
        return -1;
    }
    session->has_authority = 1U;
    session->state = IMX6ULL_SESSION_AUTHORIZED;
    return 0;
}
