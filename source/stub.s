	.text
	.globl rx_stub, nm_stub, tx_stub, set_rxdata
rx_stub:                      # from 0x15996: r0 = id, r30 = context, returns id in r4
	e_stwu %r1,-16(%r1)
	se_mflr %r3
	e_stw %r3,20(%r1)
	e_rlwinm %r3,%r0,0,16,31
	or %r4,%r30,%r30
	e_bl rx_c
	or %r4,%r3,%r3
	e_lwz %r0,20(%r1)
	se_mtlr %r0
	e_add16i %r1,%r1,16
	se_blr
nm_stub:                      # from 0x1597a: r3 = context, then Ford's own handler
	e_stwu %r1,-16(%r1)
	se_mflr %r0
	e_stw %r0,20(%r1)
	e_bl nm_c
	or %r3,%r30,%r30
	e_lwz %r0,20(%r1)
	se_mtlr %r0
	e_add16i %r1,%r1,16
	e_b ford_nm
tx_stub:                      # from 0x157f8: r27 = send slot, r29 = message number
	e_stwu %r1,-16(%r1)
	se_mflr %r0
	e_stw %r0,20(%r1)
	or %r3,%r27,%r27
	or %r4,%r29,%r29
	e_bl tx_c
	e_lwz %r0,20(%r1)
	se_mtlr %r0
	e_add16i %r1,%r1,16
	e_b irq_on
set_rxdata:
	e_lis %r4,0x4000
	e_or2i %r4,0x2b74
	e_stw %r3,0(%r4)
	se_blr
