// Copyright Neovim contributors. All rights reserved.
// Modified for Aridlin Files from Neovim v0.11.5 src/nvim/textobject.c
// (cls, fwd_word, bck_word, end_word, skip_chars). See NEOVIM-LICENSE.txt.
// The cursor walks an Android UTF-16 buffer instead of editor-global windows.
// No folds, virtual columns or configurable iskeyword. Newline is the EOL.
// Additional changes to the port are available under the Vim license.

#include <jni.h>
#include <stdbool.h>

typedef struct {
  const jchar *s;
  int i, length;
  bool bigword;
} Cursor;

static int next(const Cursor *c, int i) {
  if (i >= c->length) return c->length;
  return i + 1 + (c->s[i] >= 0xd800 && c->s[i] < 0xdc00 && i+1 < c->length
                  && c->s[i+1] >= 0xdc00 && c->s[i+1] < 0xe000);
}

static int prev(const Cursor *c, int i) {
  if (i <= 0) return 0;
  return i - 1 - (i > 1 && c->s[i-1] >= 0xdc00 && c->s[i-1] < 0xe000
                  && c->s[i-2] >= 0xd800 && c->s[i-2] < 0xdc00);
}

static bool empty(const Cursor *c) {
  return c->i < c->length && c->s[c->i]=='\n' && (!c->i || c->s[c->i-1]=='\n');
}

static int cls(const Cursor *c) {
  if (c->i >= c->length) return 0;
  int ch=c->s[c->i];
  if (ch==' ' || ch=='\t' || ch=='\n' || ch=='\r' || ch==0xa0) return 0;
  if (c->bigword) return 1;
  if (ch=='_' || (ch>='0' && ch<='9') || (ch>='A' && ch<='Z')
      || (ch>='a' && ch<='z') || ch>127) return 2;
  return 1;
}

static void fwd_word(Cursor *c, int count, bool eol) {
  while (--count>=0 && c->i<c->length) {
    int sclass=cls(c);
    c->i=next(c,c->i);
    if (sclass!=0) {
      while (cls(c)==sclass) c->i=next(c,c->i);
    }
    while (c->i<c->length && cls(c)==0) {
      if (empty(c) || (eol && !count && c->s[c->i]=='\n')) break;
      c->i=next(c,c->i);
    }
  }
}

static void bck_word(Cursor *c, int count) {
  while (--count>=0 && c->i>0) {
    c->i=prev(c,c->i);
    while (c->i>0 && cls(c)==0 && !empty(c)) c->i=prev(c,c->i);
    if (empty(c)) continue;
    int sclass=cls(c);
    while (c->i>0) {
      int old=c->i;
      c->i=prev(c,c->i);
      if (cls(c)!=sclass) { c->i=old; break; }
    }
  }
}

static void end_word(Cursor *c, int count, bool stop) {
  while (--count>=0 && c->i<c->length) {
    int sclass=cls(c);
    int before=c->i;
    c->i=next(c,c->i);
    if (sclass==0 || sclass!=cls(c)) {
      if (stop && sclass!=0) { c->i=before; stop=false; continue; }
      while (c->i<c->length && cls(c)==0) c->i=next(c,c->i);
    }
    stop=false;
    sclass=cls(c);
    if (sclass==0) break;
    while (cls(c)==sclass) c->i=next(c,c->i);
    c->i=prev(c,c->i);
  }
  if (c->i==c->length) c->i=prev(c,c->i);
}

JNIEXPORT jint JNICALL Java_pl_aridlin_files_Modal_word(
    JNIEnv *env, jclass type, jstring text, jint offset, jint motion, jint count, jint op) {
  (void)type;
  int len=(*env)->GetStringLength(env,text);
  if (offset<0 || offset>len || count<1 || count>9999) return 0;
  const jchar *s=(*env)->GetStringChars(env,text,0);
  if (!s) return offset;
  Cursor c={s,offset,len,motion>='A' && motion<='Z'};
  switch (motion|32) {
    case 'w':
      if (op=='c' && cls(&c)!=0) {
        end_word(&c,count,true);
        c.i=next(&c,c.i);
      } else fwd_word(&c,count,op!=0);
      break;
    case 'b': bck_word(&c,count); break;
    case 'e': end_word(&c,count,false); break;
  }
  (*env)->ReleaseStringChars(env,text,s);
  return c.i;
}
