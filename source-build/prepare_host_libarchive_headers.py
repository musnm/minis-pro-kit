#!/usr/bin/env python3
"""Provide only the public libarchive declarations missing from Xcode's SDK."""
from pathlib import Path
import sys

app = Path(sys.argv[1])
include = app / "deps/ish/vdso/x86"
include.mkdir(parents=True, exist_ok=True)

(include / "archive.h").write_text(r'''#ifndef MINIS_HOST_ARCHIVE_H
#define MINIS_HOST_ARCHIVE_H
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/types.h>
#include <unistd.h>
#include <time.h>
typedef int64_t la_int64_t;
typedef ssize_t la_ssize_t;
struct archive;
struct archive_entry;
#define ARCHIVE_OK 0
#define ARCHIVE_EOF 1
#define ARCHIVE_FILTER_GZIP 1
#define ARCHIVE_FORMAT_TAR_PAX_INTERCHANGE 0x30002
struct archive *archive_read_new(void);
int archive_read_support_filter_gzip(struct archive *);
int archive_read_support_format_tar(struct archive *);
int archive_read_open_filename(struct archive *, const char *, size_t);
int archive_read_next_header(struct archive *, struct archive_entry **);
la_int64_t archive_filter_bytes(struct archive *, int);
int archive_read_data_into_fd(struct archive *, int);
int archive_read_free(struct archive *);
struct archive *archive_write_new(void);
int archive_write_add_filter_gzip(struct archive *);
int archive_write_set_format_pax(struct archive *);
int archive_write_open_filename(struct archive *, const char *);
int archive_write_header(struct archive *, struct archive_entry *);
la_ssize_t archive_write_data(struct archive *, const void *, size_t);
int archive_write_close(struct archive *);
int archive_write_free(struct archive *);
int archive_errno(struct archive *);
const char *archive_error_string(struct archive *);
#endif
''')

(include / "archive_entry.h").write_text(r'''#ifndef MINIS_HOST_ARCHIVE_ENTRY_H
#define MINIS_HOST_ARCHIVE_ENTRY_H
#include "archive.h"
#include <sys/types.h>
#include <time.h>
#define AE_IFMT 0170000
#define AE_IFREG 0100000
#define AE_IFLNK 0120000
#define AE_IFSOCK 0140000
#define AE_IFCHR 0020000
#define AE_IFBLK 0060000
#define AE_IFDIR 0040000
#define AE_IFIFO 0010000
struct archive_entry_linkresolver;
struct archive_entry *archive_entry_new(void);
void archive_entry_free(struct archive_entry *);
const char *archive_entry_pathname(struct archive_entry *);
const char *archive_entry_hardlink(struct archive_entry *);
mode_t archive_entry_filetype(struct archive_entry *);
time_t archive_entry_atime(struct archive_entry *);
long archive_entry_atime_nsec(struct archive_entry *);
int archive_entry_atime_is_set(struct archive_entry *);
time_t archive_entry_mtime(struct archive_entry *);
long archive_entry_mtime_nsec(struct archive_entry *);
int archive_entry_mtime_is_set(struct archive_entry *);
mode_t archive_entry_mode(struct archive_entry *);
la_int64_t archive_entry_uid(struct archive_entry *);
la_int64_t archive_entry_gid(struct archive_entry *);
dev_t archive_entry_rdev(struct archive_entry *);
const char *archive_entry_symlink(struct archive_entry *);
la_int64_t archive_entry_size(struct archive_entry *);
void archive_entry_set_pathname(struct archive_entry *, const char *);
void archive_entry_set_ino64(struct archive_entry *, la_int64_t);
void archive_entry_set_mode(struct archive_entry *, mode_t);
void archive_entry_set_uid(struct archive_entry *, la_int64_t);
void archive_entry_set_gid(struct archive_entry *, la_int64_t);
void archive_entry_set_rdev(struct archive_entry *, dev_t);
void archive_entry_set_size(struct archive_entry *, la_int64_t);
void archive_entry_set_atime(struct archive_entry *, time_t, long);
void archive_entry_set_mtime(struct archive_entry *, time_t, long);
void archive_entry_set_ctime(struct archive_entry *, time_t, long);
void archive_entry_set_symlink(struct archive_entry *, const char *);
struct archive_entry_linkresolver *archive_entry_linkresolver_new(void);
void archive_entry_linkresolver_set_strategy(struct archive_entry_linkresolver *, int);
void archive_entry_linkresolver_free(struct archive_entry_linkresolver *);
void archive_entry_linkify(struct archive_entry_linkresolver *, struct archive_entry **, struct archive_entry **);
#endif
''')
print(f"Wrote host libarchive compatibility headers under {include}")
