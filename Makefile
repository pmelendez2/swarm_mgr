.PHONY: build check install uninstall clean help

build:
		cargo build --release

check:
		cargo fmt --check
		cargo check

install:
		install -m 0755 target/release/swarm_mgr /usr/local/bin/swarm_mgr

uninstall:
		rm -f /usr/local/bin/swarm_mgr

clean:
		cargo clean

help:
		@echo "Targets:"
		@echo "  make build      Build release binary"
		@echo "  make check      Run cargo fmt --check and cargo check"
		@echo "  make install    Install existing release binary to /usr/local/bin"
		@echo "  make uninstall  Remove /usr/local/bin/swarm_mgr"
		@echo "  make clean      Remove Cargo build output"
