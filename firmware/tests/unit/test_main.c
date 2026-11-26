/*
 * test_main.c — host unit tests (`just test-host`).
 *
 * Plain C, no framework: each test is a function, CHECK() records a failure
 * with its line and keeps going, main() runs them all and exits non-zero if
 * anything failed. Tests cover display-free logic only; anything that needs a
 * rendered screen belongs in the golden frames (tools/golden.py).
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "ui/chat_model.h"
#include "ui/ui_text.h"

static int g_checks = 0;
static int g_failed = 0;

#define CHECK(cond)                                                        \
    do {                                                                   \
        g_checks++;                                                        \
        if (!(cond)) {                                                     \
            g_failed++;                                                    \
            fprintf(stderr, "  FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        }                                                                  \
    } while (0)

/* ------------------------------------------------------------------ */
/* ui_text: the paragraph-direction rule (ui_text.h)                   */
/* ------------------------------------------------------------------ */

static void test_text_direction(void)
{
    CHECK(ui_text_base_dir(NULL) == LV_BASE_DIR_LTR);
    CHECK(ui_text_base_dir("") == LV_BASE_DIR_LTR);
    CHECK(ui_text_base_dir("Hello") == LV_BASE_DIR_LTR);
    CHECK(ui_text_base_dir("שלום") == LV_BASE_DIR_RTL);
    CHECK(ui_text_base_dir("קבוצת הורים") == LV_BASE_DIR_RTL);

    /* Neutral-only strings (digits, punctuation, emoji) do not vote. */
    CHECK(ui_text_base_dir("12:47") == LV_BASE_DIR_LTR);
    CHECK(ui_text_base_dir("🎉 !!") == LV_BASE_DIR_LTR);
    CHECK(ui_text_base_dir("מחר אין לימודים 🎉") == LV_BASE_DIR_RTL);

    /* Majority of strong letters decides; a tie stays LTR. */
    CHECK(ui_text_base_dir("Tehillim בנימין") == LV_BASE_DIR_LTR);   /* 8 vs 6 */
    CHECK(ui_text_base_dir("שלום לך hi") == LV_BASE_DIR_RTL);        /* 6 vs 2 */
    CHECK(ui_text_base_dir("ab אב") == LV_BASE_DIR_LTR);             /* tie   */
}

/* ------------------------------------------------------------------ */
/* chat_source_json: the desktop chat source (host/src)                */
/* ------------------------------------------------------------------ */

static void test_chat_source_sample(void)
{
    setenv("DUMBPHONE_CHAT_DATA", FIXTURE_CHATS, 1);
    ui_chat_list_t list;
    CHECK(ui_chat_source_load(&list) == 0);
    CHECK(list.count == 13);
    CHECK(list.archived_count == 4);

    const ui_chat_t *c = &list.chats[0];
    CHECK(strcmp(c->name, "Family") == 0);
    CHECK(c->unread == 3 && c->group && c->family && c->favorite && !c->mine);

    CHECK(list.chats[1].mine);                                /* "You:" row  */
    CHECK(strcmp(list.chats[2].last, "[voice note]") == 0);   /* as sent     */
    CHECK(strcmp(list.chats[8].name, "קבוצת הורים") == 0);    /* UTF-8 kept  */
    CHECK(ui_text_base_dir(list.chats[8].name) == LV_BASE_DIR_RTL);
    CHECK(strcmp(list.chats[12].time, "yest") == 0);
}

static void test_chat_source_missing(void)
{
    setenv("DUMBPHONE_CHAT_DATA", "/nonexistent/chats.json", 1);
    ui_chat_list_t list;
    CHECK(ui_chat_source_load(&list) < 0);   /* pinned path: no fallback */
    CHECK(list.count == 0);
    unsetenv("DUMBPHONE_CHAT_DATA");
}

int main(void)
{
    static const struct {
        const char *name;
        void (*fn)(void);
    } tests[] = {
        { "text_direction",       test_text_direction },
        { "chat_source_sample",   test_chat_source_sample },
        { "chat_source_missing",  test_chat_source_missing },
    };
    for (size_t i = 0; i < sizeof tests / sizeof tests[0]; i++) {
        int before = g_failed;
        tests[i].fn();
        printf("%s  %s\n", g_failed == before ? "ok  " : "FAIL", tests[i].name);
    }
    printf("\n%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
